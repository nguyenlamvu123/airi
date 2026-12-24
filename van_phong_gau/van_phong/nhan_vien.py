"""
Nhân viên làm việc được giao rồi nộp báo cáo cho Boss duyệt.

    NhanVienOpenCode    tác tử OpenCode CLI (mặc định), xem tac_tu.py
    NhanVienClaudeCode  tác tử Claude Code CLI, xem tac_tu.py
    NhanVienClaude      một lời gọi Messages API cho mỗi lần làm; chi phí tính từ usage
    NhanVienGiaLap      báo cáo dựng sẵn, không gọi mạng, không tốn tiền

Call stack khi bấm "Làm việc" trên giao diện:

    giao_dien  -> run.io_bound(lam_viec, vp, viec_id, nv)
    lam_viec   -> VanPhong.bat_dau (nếu việc còn 'moi')
               -> nv.lam(nhan_vat, viec, gop_y)          (gop_y = lý do Boss trả lại lần gần nhất)
               -> VanPhong.bao_cao(noi_dung, chi_phi_usd, mo_hinh)

Vì sao tự gọi Messages API chứ không dùng Managed Agents: bản thử cần chạy trọn trên máy, mỗi việc chỉ là
một lượt hỏi–đáp không có công cụ, và trạng thái việc đã nằm trong SQLite của mình.
"""
import logging
import os
from dataclasses import dataclass
from pathlib import Path

import anthropic

from .du_lieu import TEN_TRANG_THAI, LoiVanPhong

log = logging.getLogger("van_phong.nhan_vien")

MO_HINH_MAC_DINH = "claude-opus-5-6"
LOAI_NHAN_VIEN = ("opencode", "claudecode", "claude", "gia_lap")
EFFORT_HOP_LE = ("low", "medium", "high", "xhigh", "max")
# USD / 1 triệu token (input, output), bảng giá Anthropic ngày 10/12/2026. Mô hình không có trong bảng thì chi phí = None.
GIA_USD_MOI_TRIEU = {
    "claude-opus-5-6": (4.0, 20.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-4-8": (5.0, 25.0),
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


@dataclass
class KetQua:
    noi_dung: str
    chi_phi_usd: float | None
    mo_hinh: str


class NhanVienGiaLap:
    ten = "gia_lap"

    def lam(self, nhan_vat, viec, gop_y=None):
        sua = f" Đã sửa theo góp ý: {gop_y}." if gop_y else ""
        return KetQua(f"[{nhan_vat['ten']}] Đã làm xong: {viec['tieu_de']}.{sua} (Báo cáo giả lập, không gọi Claude.)",
                      0.0, "gia_lap")


class NhanVienClaude:
    ten = "claude"

    def __init__(self, model=MO_HINH_MAC_DINH, effort="medium", max_tokens=8000):
        self.model, self.effort, self.max_tokens = model, effort, max_tokens
        # thông tin đăng nhập: SDK tự đọc ANTHROPIC_API_KEY hoặc hồ sơ của `ant auth login`
        self.client = anthropic.Anthropic()

    def lam(self, nhan_vat, viec, gop_y=None):
        system = (f"Bạn là {nhan_vat['ten']}, {nhan_vat['vai_tro']} trong một văn phòng nhỏ. {nhan_vat['mo_ta']}\n"
                  "Làm nhiệm vụ được giao rồi viết báo cáo ngắn bằng tiếng Việt để Boss duyệt: đã làm gì, kết quả, "
                  "việc còn lại. Không bịa số liệu; thiếu thông tin thì nói rõ cần gì.").strip()
        noi_dung = f"Nhiệm vụ: {viec['tieu_de']}"
        if viec["mo_ta"]:
            noi_dung += f"\n\nMô tả: {viec['mo_ta']}"
        if gop_y:
            noi_dung += f"\n\nBáo cáo lần trước:\n{viec['bao_cao']}\n\nBoss trả lại với lý do: {gop_y}\nHãy làm lại."
        try:
            resp = self.client.beta.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=[{"role": "user", "content": noi_dung}],
                output_config={"effort": self.effort},
                # khi mô hình chính từ chối vì chính sách, server thử lại trên mô hình dự phòng mặc định
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.APIError as e:
            raise LoiVanPhong(f"lỗi gọi Claude cho việc #{viec['id']}: {type(e).__name__}: {e}") from e

        chi_phi = tinh_chi_phi(resp.model or self.model, resp.usage)
        log.info("[claude] việc #%s model=%s stop=%s in=%s out=%s chi_phi=%s", viec["id"], resp.model,
                 resp.stop_reason, resp.usage.input_tokens, resp.usage.output_tokens, chi_phi)
        if resp.stop_reason == "refusal":
            loai = getattr(resp.stop_details, "category", None)
            raise LoiVanPhong(f"Claude từ chối việc #{viec['id']} (category={loai}); "
                              f"việc vẫn ở '{TEN_TRANG_THAI['dang_thuc_hien']}'")
        chu = "".join(b.text for b in resp.content if b.type == "text").strip()
        if not chu:
            raise LoiVanPhong(f"Claude không trả lời chữ nào cho việc #{viec['id']} (stop_reason={resp.stop_reason})")
        if resp.stop_reason == "max_tokens":
            chu += "\n\n[Báo cáo bị cắt vì chạm max_tokens]"
        return KetQua(chu, chi_phi, resp.model or self.model)


def tinh_chi_phi(mo_hinh, usage):
    gia = GIA_USD_MOI_TRIEU.get(mo_hinh)
    if gia is None:
        return None
    return round((usage.input_tokens * gia[0] + usage.output_tokens * gia[1]) / 1_000_000, 6)


def thu_muc_viec_mac_dinh():
    """Ngoài repo, để tác tử CLI không đọc CLAUDE.md / AGENTS.md của repo chứa bản thử."""
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "van_phong_gau" / "viec"


def _so_duong(env, khoa, mac_dinh, kieu, mo_ta):
    gia_tri = (env.get(khoa) or "").strip()
    if not gia_tri:
        return mac_dinh
    try:
        so = kieu(gia_tri)
    except ValueError:
        so = 0
    if so <= 0:
        raise ValueError(f"{khoa} phải là {mo_ta}, nhận '{gia_tri}'")
    return so


def chon_nhan_vien(env, thu_muc_viec=None):
    """NHAN_VIEN = opencode (trống = opencode) | claudecode | claude | gia_lap. Biến trống = giá trị mặc định.
    claudecode: CLAUDE_CODE_MODEL, CLAUDE_CODE_MAX_USD (1); opencode: OPENCODE_MODEL ("provider/model");
    cả hai: TAC_TU_TIMEOUT (900 giây), thư mục việc = thu_muc_viec hoặc thu_muc_viec_mac_dinh().
    claude: CLAUDE_MODEL, CLAUDE_EFFORT."""
    loai = (env.get("NHAN_VIEN") or "").strip().lower() or "opencode"
    if loai == "gia_lap":
        return NhanVienGiaLap()
    if loai in ("opencode", "claudecode"):
        from .tac_tu import NhanVienClaudeCode, NhanVienOpenCode     # tac_tu dùng KetQua của module này
        chung = {"thu_muc_viec": thu_muc_viec or thu_muc_viec_mac_dinh(),
                 "timeout": _so_duong(env, "TAC_TU_TIMEOUT", 900, int, "số giây nguyên dương")}
        if loai == "opencode":
            return NhanVienOpenCode(model=(env.get("OPENCODE_MODEL") or "").strip() or None, **chung)
        return NhanVienClaudeCode(model=(env.get("CLAUDE_CODE_MODEL") or "").strip() or None,
                                  max_usd=_so_duong(env, "CLAUDE_CODE_MAX_USD", 1.0, float, "số dương"), **chung)
    if loai != "claude":
        raise ValueError(f"NHAN_VIEN lạ '{loai}' (hợp lệ: {', '.join(LOAI_NHAN_VIEN)})")
    effort = (env.get("CLAUDE_EFFORT") or "").strip() or "medium"
    if effort not in EFFORT_HOP_LE:
        raise ValueError(f"CLAUDE_EFFORT lạ '{effort}' (hợp lệ: {', '.join(EFFORT_HOP_LE)})")
    return NhanVienClaude(model=(env.get("CLAUDE_MODEL") or "").strip() or MO_HINH_MAC_DINH, effort=effort)


def lam_viec(vp, viec_id, nv):
    """Cho nhân viên làm việc #viec_id: việc 'moi' thì bắt đầu trước; làm xong nộp báo cáo (sang Chờ duyệt)."""
    viec = vp.lay_viec(viec_id)
    if viec["trang_thai"] == "moi":
        viec = vp.bat_dau(viec_id)
    elif viec["trang_thai"] != "dang_thuc_hien":
        raise LoiVanPhong(f"việc #{viec_id} đang '{TEN_TRANG_THAI[viec['trang_thai']]}', không thể giao cho nhân viên"
                          f" làm (cần '{TEN_TRANG_THAI['moi']}' hoặc '{TEN_TRANG_THAI['dang_thuc_hien']}')")
    kq = nv.lam(vp.lay_nhan_vat(viec["nhan_vat_id"]), viec, vp.gop_y_moi_nhat(viec_id))
    return vp.bao_cao(viec_id, kq.noi_dung, kq.chi_phi_usd, kq.mo_hinh)

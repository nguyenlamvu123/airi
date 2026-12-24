"""
Nhân viên là một tác tử CLI chạy trên máy: Claude Code (`claude -p`) hoặc OpenCode (`opencode run`).

Mỗi việc có một thư mục riêng <thu_muc_viec>/<mã việc>/: tác tử chạy với cwd ở đó, tệp kết quả để ở đó,
làm lại sau khi Boss trả lại thì dùng lại đúng thư mục ấy. Câu trả lời cuối của tác tử là báo cáo.

Call stack (từ nhan_vien.lam_viec):

    NhanVienCli.lam
      -> de_bai                      (vai trò + nhiệm vụ + báo cáo cũ và lý do trả lại nếu có)
      -> _chuan_bi(thu_muc)          (OpenCode: ghi opencode.json giới hạn quyền)
      -> subprocess.run(argv, cwd=thu_muc, timeout=...)
      -> _doc(tien_trinh)            -> (báo cáo, chi phí USD, mô hình)

Quyền (cả hai đều KHÔNG có shell, không đọc .env):
    Claude Code  --tools Read,Glob,Grep,Write,Edit,WebSearch,WebFetch; --permission-mode acceptEdits chỉ tự
                 chấp nhận sửa tệp trong cwd; việc cần hỏi quyền (sửa ngoài cwd...) bị từ chối vì -p không có
                 ai để hỏi; --strict-mcp-config, --disable-slash-commands, --settings tắt hook.
                 Học từ AIRI apps/stage-tamagotchi/src/main/libs/agent/backends/claude/transport.ts.
    OpenCode     opencode.json trong cwd theo lược đồ V2 (https://opencode.ai/docs/permissions/): allow * rồi deny
                 shell, external_directory, đọc *.env. CHƯA chạy thử với opencode thật (máy dev chưa cài);
                 định dạng --format json lấy từ mã nguồn V2 packages/cli/src/run/noninteractive.ts.

Đề bài và thư mục việc nên để ngoài repo (mặc định ~/.local/share/van_phong_gau/viec): cả hai CLI đọc
CLAUDE.md / AGENTS.md của các thư mục cha, đặt trong repo thì tác tử nhận luôn hướng dẫn của repo.
"""
import json
import logging
import subprocess
from pathlib import Path

from .du_lieu import TEN_TRANG_THAI, LoiVanPhong
from .nhan_vien import KetQua

log = logging.getLogger("van_phong.tac_tu")

CON_LAI = f"việc vẫn ở '{TEN_TRANG_THAI['dang_thuc_hien']}'"


def de_bai(nhan_vat, viec, gop_y=None):
    phan = [f"Bạn là {nhan_vat['ten']}, {nhan_vat['vai_tro']} trong một văn phòng nhỏ. {nhan_vat['mo_ta']}".strip(),
            f"Nhiệm vụ: {viec['tieu_de']}"]
    if viec["mo_ta"]:
        phan.append(f"Mô tả: {viec['mo_ta']}")
    if gop_y:
        phan.append(f"Báo cáo lần trước:\n{viec['bao_cao']}\n\nBoss trả lại với lý do: {gop_y}\nHãy làm lại.")
    phan.append("Thư mục hiện tại dành riêng cho việc này: tệp kết quả (nếu có) lưu ở đây, không đọc hay sửa gì "
                "ngoài thư mục này.\nCâu trả lời cuối cùng của bạn là báo cáo ngắn bằng tiếng Việt để Boss duyệt: "
                "đã làm gì, kết quả, việc còn lại. Không bịa số liệu; thiếu thông tin thì nói rõ cần gì.")
    return "\n\n".join(phan)


def _duoi(chu, n=300):
    """Đoạn cuối của stdout/stderr, gộp một dòng, để hiện trong thông báo lỗi."""
    chu = " ".join((chu or "").split())
    return chu if len(chu) <= n else "…" + chu[-n:]


class NhanVienCli:
    ten = ""             # giá trị NHAN_VIEN
    ten_hien = ""        # tên hiện trên giao diện / trong lỗi
    lenh = ""            # tên chương trình
    cai_dat = ""         # gợi ý cài đặt khi không tìm thấy lệnh
    tep_an = ()          # tệp do mình ghi vào thư mục việc, không liệt kê trong báo cáo

    def __init__(self, thu_muc_viec, model=None, timeout=900):
        self.thu_muc_viec, self.model, self.timeout = Path(thu_muc_viec), model, timeout

    def lam(self, nhan_vat, viec, gop_y=None):
        thu_muc = self.thu_muc_viec / viec["ma"]
        thu_muc.mkdir(parents=True, exist_ok=True)
        self._chuan_bi(thu_muc)
        argv, dau_vao = self._lenh(de_bai(nhan_vat, viec, gop_y))
        log.info("[%s] việc #%s chạy trong %s", self.ten, viec["id"], thu_muc)
        try:
            tt = subprocess.run(argv, cwd=thu_muc, input=dau_vao,
                                stdin=None if dau_vao is not None else subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=self.timeout)
        except FileNotFoundError as e:
            raise LoiVanPhong(f"chưa cài {self.ten_hien}: không tìm thấy lệnh '{argv[0]}' ({self.cai_dat})") from e
        except subprocess.TimeoutExpired as e:
            raise LoiVanPhong(f"{self.ten_hien} làm việc #{viec['id']} quá {self.timeout} giây nên đã bị dừng; "
                              f"{CON_LAI}") from e
        bao_cao, chi_phi, mo_hinh = self._doc(tt, viec)
        tep = sorted(f.name for f in thu_muc.iterdir() if f.name not in self.tep_an)
        if tep:
            bao_cao += "\n\nTệp trong thư mục việc: " + ", ".join(tep)
        log.info("[%s] việc #%s xong, mã thoát %s, chi phí %s", self.ten, viec["id"], tt.returncode, chi_phi)
        return KetQua(bao_cao, chi_phi, mo_hinh)

    def _chuan_bi(self, thu_muc):
        pass


class NhanVienClaudeCode(NhanVienCli):
    ten, ten_hien, lenh = "claudecode", "Claude Code", "claude"
    cai_dat = "xem https://code.claude.com/docs"
    CONG_CU = "Read,Glob,Grep,Write,Edit,WebSearch,WebFetch"
    CAI_DAT_PHIEN = {"disableAllHooks": True, "permissions": {"deny": ["Read(**/.env)", "Read(**/.env.*)"]}}

    def __init__(self, thu_muc_viec, model=None, timeout=900, max_usd=1.0):
        super().__init__(thu_muc_viec, model, timeout)
        self.max_usd = max_usd

    def _lenh(self, noi_dung):
        argv = [self.lenh, "-p", "--output-format", "json", "--permission-mode", "acceptEdits",
                "--tools", self.CONG_CU, "--allowedTools", "WebSearch,WebFetch",
                "--strict-mcp-config", "--disable-slash-commands",
                "--settings", json.dumps(self.CAI_DAT_PHIEN), "--no-session-persistence",
                "--max-budget-usd", f"{self.max_usd:g}"]
        if self.model:
            argv += ["--model", self.model]
        return argv, noi_dung                     # đề bài qua stdin: không vướng giới hạn độ dài argv

    def _doc(self, tt, viec):
        try:
            kq = json.loads(tt.stdout)
        except ValueError:
            raise LoiVanPhong(f"Claude Code không trả JSON cho việc #{viec['id']} (mã thoát {tt.returncode}): "
                              f"{_duoi(tt.stderr) or _duoi(tt.stdout)}") from None
        if kq.get("is_error") or kq.get("subtype") != "success":
            raise LoiVanPhong(f"Claude Code báo lỗi khi làm việc #{viec['id']} ({kq.get('subtype')}); {CON_LAI}")
        bao_cao = (kq.get("result") or "").strip()
        if not bao_cao:
            raise LoiVanPhong(f"Claude Code không trả lời chữ nào cho việc #{viec['id']}; {CON_LAI}")
        tu_choi = sorted({d.get("tool_name", "?") for d in kq.get("permission_denials") or []})
        if tu_choi:
            bao_cao += f"\n\n[Claude Code bị từ chối quyền: {', '.join(tu_choi)}]"
        mo_hinh = ",".join(kq.get("modelUsage") or {}) or self.model
        return bao_cao, kq.get("total_cost_usd"), f"claude-code:{mo_hinh}" if mo_hinh else "claude-code"


class NhanVienOpenCode(NhanVienCli):
    ten, ten_hien, lenh = "opencode", "OpenCode", "opencode"
    cai_dat = "cài: curl -fsSL https://opencode.ai/v2/install | bash"
    tep_an = ("opencode.json",)
    CAU_HINH = {"$schema": "https://opencode.ai/config.json", "permissions": [
        {"action": "*", "resource": "*", "effect": "allow"},
        {"action": "shell", "resource": "*", "effect": "deny"},
        {"action": "external_directory", "resource": "*", "effect": "deny"},
        {"action": "read", "resource": "*.env", "effect": "deny"},
        {"action": "read", "resource": "*.env.*", "effect": "deny"},
    ]}

    def _chuan_bi(self, thu_muc):
        (thu_muc / "opencode.json").write_text(json.dumps(self.CAU_HINH, indent=2) + "\n", encoding="utf-8")

    def _lenh(self, noi_dung):
        argv = [self.lenh, "run", "--format", "json"]
        if self.model:
            argv += ["--model", self.model]
        return argv + [noi_dung], None

    def _doc(self, tt, viec):
        doan, loi, chi_phi = [], [], 0.0             # doan: (messageID, text)
        for dong in tt.stdout.splitlines():
            if not dong.startswith("{"):
                continue
            try:
                sk = json.loads(dong)
            except ValueError:
                continue
            phan = sk.get("part") or {}
            if sk.get("type") == "text" and phan.get("text"):
                doan.append((phan.get("messageID"), phan["text"]))
            elif sk.get("type") == "step_finish" and isinstance(phan.get("cost"), (int, float)):
                chi_phi += phan["cost"]
            elif sk.get("type") == "error":
                loi.append((sk.get("error") or {}).get("message", "lỗi không rõ"))
        if tt.returncode != 0:
            ly_do = "; ".join(loi) or _duoi(tt.stderr) or _duoi(tt.stdout)
            raise LoiVanPhong(f"OpenCode báo lỗi khi làm việc #{viec['id']} (mã thoát {tt.returncode}): {ly_do}; "
                              f"{CON_LAI}")
        if not doan:
            raise LoiVanPhong(f"OpenCode không trả lời chữ nào cho việc #{viec['id']}; {CON_LAI}")
        cuoi = doan[-1][0]
        bao_cao = "\n".join(t for m, t in doan if m == cuoi).strip()
        return bao_cao, round(chi_phi, 6), f"opencode:{self.model}" if self.model else "opencode"

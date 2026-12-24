"""
Golden-file test cho bản thử "Văn phòng gấu" (gói van_phong/, trừ giao_dien.py).

File này KHÔNG chứa test case nào. Test case nằm trong dữ liệu:

    tests/input/testcaseN/mota.txt        mô tả tiếng Việt: mục đích, đầu vào, kỳ vọng, vì sao quan trọng
    tests/input/testcaseN/params.json     khoá "kind" chọn loại kịch bản (xem bảng dưới)
    tests/input/testcaseN/responses.json  (tuỳ chọn) phản hồi Claude GIẢ, theo thứ tự gọi:
                                          {text, stop_reason, model, usage{input_tokens, output_tokens},
                                           stop_details{category, explanation}?}
                                          hoặc {raise: "APIConnectionError", message}

    kind "kich_ban"        chạy lần lượt các bước trên du_lieu.VanPhong với đồng hồ GIẢ.
                           params: nhan_vien ("gia_lap" mặc định | "claude"), model (tuỳ chọn),
                           buoc [{t, lam, ...đối số}]; lam là tên hàm của VanPhong, hoặc
                           "lam_viec" (nhan_vien.lam_viec với viec_id), hoặc "mo_lai" (đóng rồi mở lại DB)
                           -> expect/ket_qua.json  [{lam, tra_ve} | {lam, loi}] từng bước
                              expect/trang_thai.json {nhan_vat, viec, lich_su} sau bước cuối
                              expect/goi.json        các lời gọi Claude (đối số của beta.messages.create)
    kind "bo_tri"          bo_tri.bo_tri(nhan_vat, viec) -> expect/bo_tri.json
    kind "chon_nhan_vien"  nhan_vien.chon_nhan_vien(env) cho từng env -> expect/chon.json ({ten, model?, effort?}
                           hoặc {loi}),
                           expect/tao_client.json (số lần dựng client Anthropic)

    tests/actual/testcaseN/...            sinh ra khi chạy rồi đem so với expect/ (nằm trong .gitignore);
                                          chỉ so các file có trong expect/testcaseN/

Thêm test case = thêm thư mục, không sửa file Python này.

Chạy:  .venv/bin/python -m unittest discover -s tests -v
       .venv/bin/python -m unittest tests.test_van_phong.TestGolden.test_testcase3 -v

Không có lời gọi mạng thật: anthropic.Anthropic trong van_phong.nhan_vien luôn bị thay bằng client giả;
lời gọi Claude ngoài kịch bản trong responses.json làm test fail.
"""
import json
import logging
import shutil
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import anthropic
import httpx2

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
sys.path.insert(0, str(ROOT))

INPUT, EXPECT, ACTUAL = BASE / "input", BASE / "expect", BASE / "actual"

# nhiều testcase cố tình cho Claude lỗi/từ chối; tắt log của gói để output test không lẫn tiếng ồn
logging.getLogger("van_phong").setLevel(logging.CRITICAL)


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def doc_json(path, mac_dinh=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else mac_dinh


class ClientGia:
    """Đứng thay anthropic.Anthropic: trả phản hồi theo kịch bản, ghi lại đối số mỗi lần gọi."""

    def __init__(self, kich_ban, goi):
        self._kich_ban, self._goi = kich_ban, goi
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self._goi.append(json.loads(json.dumps(kw, ensure_ascii=False)))   # chụp lại, không giữ tham chiếu
        if not self._kich_ban:
            raise AssertionError(f"gọi Claude ngoài kịch bản (lần {len(self._goi)})")
        spec = self._kich_ban.pop(0)
        if "raise" in spec:
            loi = getattr(anthropic, spec["raise"])
            raise loi(message=spec["message"], request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages"))
        chi_tiet = spec.get("stop_details")
        return SimpleNamespace(
            model=spec.get("model", "claude-opus-5-6"),
            stop_reason=spec.get("stop_reason", "end_turn"),
            stop_details=SimpleNamespace(**chi_tiet) if chi_tiet else None,
            content=[SimpleNamespace(type="text", text=spec["text"])] if spec.get("text") else [],
            usage=SimpleNamespace(**spec["usage"]),
        )


def chay_kich_ban(params, out, kich_ban, goi):
    from van_phong import du_lieu, nhan_vien

    gio = {"t": "2026-12-24T09:00:00"}
    duong_dan = out / "van_phong.db"
    vp = du_lieu.VanPhong(duong_dan, dong_ho=lambda: gio["t"])
    if params.get("nhan_vien", "gia_lap") == "claude":
        nv = nhan_vien.NhanVienClaude(model=params.get("model", nhan_vien.MO_HINH_MAC_DINH))
    else:
        nv = nhan_vien.NhanVienGiaLap()

    ket_qua = []
    for buoc in params["buoc"]:
        buoc = dict(buoc)
        gio["t"] = buoc.pop("t", gio["t"])
        lam = buoc.pop("lam")
        try:
            if lam == "mo_lai":
                vp.dong()
                vp = du_lieu.VanPhong(duong_dan, dong_ho=lambda: gio["t"])
                tra_ve = None
            elif lam == "lam_viec":
                tra_ve = nhan_vien.lam_viec(vp, buoc["viec_id"], nv)
            else:
                tra_ve = getattr(vp, lam)(**buoc)
            ket_qua.append({"lam": lam, "tra_ve": tra_ve})
        except du_lieu.LoiVanPhong as e:
            ket_qua.append({"lam": lam, "loi": str(e)})

    dump(out / "ket_qua.json", ket_qua)
    dump(out / "trang_thai.json", {"nhan_vat": vp.danh_sach_nhan_vat(), "viec": vp.danh_sach_viec(),
                                    "lich_su": vp.lich_su()})
    vp.dong()


def run_case(name):
    inp, out = INPUT / name, ACTUAL / name
    params = doc_json(inp / "params.json")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    kich_ban = doc_json(inp / "responses.json", [])
    goi, so_client = [], {"n": 0}

    def tao_client(*_a, **_kw):
        so_client["n"] += 1
        return ClientGia(kich_ban, goi)

    with patch("van_phong.nhan_vien.anthropic.Anthropic", side_effect=tao_client):
        if params["kind"] == "kich_ban":
            chay_kich_ban(params, out, kich_ban, goi)
        elif params["kind"] == "bo_tri":
            from van_phong.bo_tri import bo_tri
            dump(out / "bo_tri.json", bo_tri(params["nhan_vat"], params["viec"]))
        elif params["kind"] == "chon_nhan_vien":
            from van_phong.nhan_vien import chon_nhan_vien
            chon = []
            for env in params["env"]:
                try:
                    nv = chon_nhan_vien(env)
                    chon.append({k: getattr(nv, k) for k in ("ten", "model", "effort") if hasattr(nv, k)})
                except ValueError as e:
                    chon.append({"loi": str(e)})
            dump(out / "chon.json", chon)
        else:
            raise AssertionError(f"kind lạ: {params['kind']}")

    dump(out / "goi.json", goi)
    dump(out / "tao_client.json", so_client["n"])
    return out


class TestGolden(unittest.TestCase):
    maxDiff = None


def _make_test(name):
    def test(self):
        out = run_case(name)
        for f in sorted((EXPECT / name).rglob("*.json")):
            rel = f.relative_to(EXPECT / name)
            with self.subTest(file=str(rel)):
                self.assertTrue((out / rel).exists(), f"thiếu actual/{name}/{rel}")
                self.assertEqual(doc_json(f), doc_json(out / rel), f"{name}/{rel} khác expect")
    return test


for _d in sorted(INPUT.glob("testcase*"), key=lambda p: int(p.name.removeprefix("testcase"))):
    setattr(TestGolden, f"test_{_d.name}", _make_test(_d.name))


if __name__ == "__main__":
    unittest.main()

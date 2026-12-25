"""
Golden-file test cho bản thử "Văn phòng gấu" (gói van_phong/, trừ giao_dien.py).

File này KHÔNG chứa test case nào. Test case nằm trong dữ liệu:

    tests/input/testcaseN/mota.txt        mô tả tiếng Việt: mục đích, đầu vào, kỳ vọng, vì sao quan trọng
    tests/input/testcaseN/params.json     khoá "kind" chọn loại kịch bản (xem bảng dưới)
    tests/input/testcaseN/responses.json  (tuỳ chọn) phản hồi Claude GIẢ, theo thứ tự gọi:
                                          {text, stop_reason, model, usage{input_tokens, output_tokens},
                                           stop_details{category, explanation}?}
                                          hoặc {raise: "APIConnectionError", message}
    tests/input/testcaseN/tien_trinh.json (tuỳ chọn) kết quả GIẢ của subprocess.run khi nhân viên CLI
                                          (claudecode, opencode) chạy, theo thứ tự gọi:
                                          {stdout | stdout_dong [object hoặc chuỗi, mỗi phần tử một dòng],
                                           stderr?, returncode?, tao_tep? {tên: nội dung} (tệp nhân viên "tạo ra"
                                           trong thư mục việc)} hoặc {raise: "FileNotFoundError" | "TimeoutExpired"}

    kind "kich_ban"        chạy lần lượt các bước trên du_lieu.VanPhong với đồng hồ GIẢ.
                           params: nhan_vien ("gia_lap" mặc định | "claude" | "claudecode" | "opencode"),
                           env (tuỳ chọn, như biến môi trường của chon_nhan_vien),
                           buoc [{t, lam, ...đối số}]; lam là tên hàm của VanPhong, hoặc
                           "lam_viec" (nhan_vien.lam_viec với viec_id), hoặc "mo_lai" (đóng rồi mở lại DB)
                           -> expect/ket_qua.json  [{lam, tra_ve} | {lam, loi}] từng bước
                              expect/trang_thai.json {nhan_vat, viec, lich_su} sau bước cuối
                              expect/goi.json        các lời gọi Claude (đối số của beta.messages.create)
                              expect/lenh.json       các lần chạy CLI: argv, cwd (tính từ actual/testcaseN),
                                                     input, stdin, timeout, tep_truoc (tệp có sẵn trong cwd),
                                                     cau_hinh (nội dung opencode.json trong cwd nếu có)
    kind "bo_tri"          bo_tri.bo_tri(nhan_vat, viec) -> expect/bo_tri.json
    kind "cua"             cua.cau_hinh_cua(env, goc) cho từng env; params: goc (thư mục van_phong_gau giả, tính từ
                           input/testcaseN; vir_pet giả nằm cạnh nó), env [..] ("$INPUT" = input/testcaseN);
                           vir_pet_gia: true = testcase cần thư mục vir_pet giả, thiếu thì fail rõ lý do.
                           LƯU Ý: .git/info/exclude của máy dev có dòng "vir_pet/" (khớp mọi cấp) nên file vir_pet
                           giả phải thêm bằng `git add -f`, nếu không sẽ lặng lẽ không vào commit.
                           -> expect/cua.json (cấu hình hai cánh cửa hoặc {loi}), đường dẫn ghi dạng $INPUT/...
    kind "con_song"        cua.con_song(url) cho từng url với urllib.request.urlopen GIẢ theo params.kich_ban
                           [{status} | {raise: "HTTPError", code} | {raise: "URLError", ly_do} | {raise: "TimeoutError"}]
                           -> expect/con_song.json [true|false], expect/mo_url.json (url, timeout từng lần mở)
    kind "compose"         đọc file đóng gói THẬT trong van_phong_gau/ (docker-compose.yml, compose.tuyendung.yml, Dockerfile,
                           .dockerignore, docker/airi-nginx.conf, .env.example) và rút các điểm phải giữ theo
                           params.phan: dich_vu | moi_truong | dockerfile | tuyendung_nginx | bien -> expect/compose.json
                           (cần PyYAML: requirements-dev.txt)
    kind "chuan_bi_cua"    cua.chuan_bi_cua(env, goc) với nicegui.app GIẢ (routes có sẵn "/" của văn phòng);
                           lichsu/web.py của vir_pet giả ghi lời gọi dung_server và thêm route như bản thật
                           -> expect/cua.json, routes.json ([path, name] sau khi gắn), dung_server.json
    kind "chon_nhan_vien"  nhan_vien.chon_nhan_vien(env) cho từng env -> expect/chon.json
                           ({ten, model?, effort?, max_usd?, timeout?} hoặc {loi}),
                           expect/tao_client.json (số lần dựng client Anthropic)

    tests/actual/testcaseN/...            sinh ra khi chạy rồi đem so với expect/ (nằm trong .gitignore);
                                          chỉ so các file có trong expect/testcaseN/

Thêm test case = thêm thư mục, không sửa file Python này.

Chạy:  .venv/bin/python -m unittest discover -s tests -v
       .venv/bin/python -m unittest tests.test_van_phong.TestGolden.test_testcase3 -v

Không có lời gọi mạng thật, không chạy CLI thật: anthropic.Anthropic trong van_phong.nhan_vien và
subprocess.run trong van_phong.tac_tu luôn bị thay bằng bản giả; gọi ngoài kịch bản trong responses.json /
tien_trinh.json làm test fail.
"""
import json
import logging
import shutil
import subprocess
import sys
import urllib.error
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


def tom_tat_compose(phan):
    """Rút các điểm phải giữ của phần đóng gói Docker (cổng, mạng, biến môi trường, nội dung image...)."""
    import re

    import yaml

    def doc(ten):
        return (ROOT / ten).read_text(encoding="utf-8")

    def dong_that(chu):
        return [" ".join(d.split()) for d in chu.splitlines() if d.strip() and not d.strip().startswith("#")]

    compose = yaml.safe_load(doc("docker-compose.yml"))
    if phan == "dich_vu":
        giu = ("image", "build", "network_mode", "user", "ports", "profiles", "restart", "env_file", "volumes",
               "depends_on")
        return {"name": compose["name"], "volumes": sorted(compose.get("volumes") or {}),
                "dich_vu": {ten: {**{k: dv[k] for k in giu if k in dv}, "healthcheck": "healthcheck" in dv}
                            for ten, dv in compose["services"].items()}}
    if phan == "moi_truong":
        return {ten: dv.get("environment", {}) for ten, dv in compose["services"].items()}
    if phan == "dockerfile":
        lenh, gop = [], []
        for d in dong_that(doc("Dockerfile")):
            if d.endswith("\\"):
                gop.append(d[:-1].strip())
                continue
            lenh.append(" ".join(gop + [d]))
            gop = []
        return {"dockerfile": lenh, "dockerignore": dong_that(doc(".dockerignore"))}
    if phan == "tuyendung_nginx":
        return {"compose.tuyendung.yml": yaml.safe_load(doc("compose.tuyendung.yml")),
                "airi-nginx.conf": dong_that(doc("docker/airi-nginx.conf"))}
    if phan == "bien":
        dung = sorted(set(re.findall(r"\$\{([A-Z_][A-Z0-9_]*)", doc("docker-compose.yml") + doc("compose.tuyendung.yml"))))
        co = set(re.findall(r"^#?\s*([A-Z_][A-Z0-9_]*)=", doc(".env.example"), flags=re.M))
        return {"bien_compose": dung, "thieu_trong_env_example": [b for b in dung if b not in co]}
    raise AssertionError(f"phan lạ: {phan}")


def thay_env(env, inp):
    """"$INPUT" trong giá trị env -> đường dẫn thật của input/testcaseN."""
    return {k: v.replace("$INPUT", str(inp)) for k, v in env.items()}


def ve_input(du_lieu, inp):
    """Đường dẫn thật của input/testcaseN -> "$INPUT", để expect không phụ thuộc máy."""
    return json.loads(json.dumps(du_lieu, ensure_ascii=False).replace(str(inp), "$INPUT"))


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


class TienTrinhGia:
    """Đứng thay subprocess.run trong van_phong.tac_tu: ghi lại lệnh, trả kết quả theo tien_trinh.json."""

    def __init__(self, kich_ban, goc, lenh):
        self._kich_ban, self._goc, self._lenh = kich_ban, goc, lenh

    def __call__(self, argv, *, cwd, input=None, stdin=None, timeout=None, **_kw):
        cwd = Path(cwd)
        cau_hinh = cwd / "opencode.json"
        self._lenh.append({
            "argv": list(argv), "cwd": cwd.relative_to(self._goc).as_posix(), "input": input,
            "stdin": "devnull" if stdin == subprocess.DEVNULL else stdin, "timeout": timeout,
            "tep_truoc": sorted(f.name for f in cwd.iterdir()),
            "cau_hinh": doc_json(cau_hinh) if cau_hinh.exists() else None,
        })
        if not self._kich_ban:
            raise AssertionError(f"chạy CLI ngoài kịch bản (lần {len(self._lenh)}): {argv[:2]}")
        spec = self._kich_ban.pop(0)
        if spec.get("raise") == "FileNotFoundError":
            raise FileNotFoundError(2, "No such file or directory", argv[0])
        if spec.get("raise") == "TimeoutExpired":
            raise subprocess.TimeoutExpired(argv, timeout)
        for ten, noi_dung in spec.get("tao_tep", {}).items():
            (cwd / ten).write_text(noi_dung, encoding="utf-8")
        if "stdout_dong" in spec:
            stdout = "".join((d if isinstance(d, str) else json.dumps(d, ensure_ascii=False)) + "\n"
                             for d in spec["stdout_dong"])
        else:
            stdout = spec.get("stdout", "")
        return subprocess.CompletedProcess(argv, spec.get("returncode", 0), stdout, spec.get("stderr", ""))


def chay_kich_ban(params, out, kich_ban, goi):
    from van_phong import du_lieu, nhan_vien

    gio = {"t": "2026-12-24T09:00:00"}
    duong_dan = out / "van_phong.db"
    vp = du_lieu.VanPhong(duong_dan, dong_ho=lambda: gio["t"])
    nv = nhan_vien.chon_nhan_vien({"NHAN_VIEN": params.get("nhan_vien", "gia_lap"), **params.get("env", {})},
                                  thu_muc_viec=out / "viec")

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
    if params.get("vir_pet_gia"):
        gia = (inp / params["goc"]).parent / "vir_pet" / "lichsu" / "web.py"
        assert gia.is_file(), (f"thiếu vir_pet giả {gia}: nhiều khả năng bị dòng 'vir_pet/' trong .git/info/exclude "
                               "chặn khi commit; thêm lại bằng git add -f")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    kich_ban = doc_json(inp / "responses.json", [])
    tien_trinh = doc_json(inp / "tien_trinh.json", [])
    goi, so_client, lenh = [], {"n": 0}, []

    def tao_client(*_a, **_kw):
        so_client["n"] += 1
        return ClientGia(kich_ban, goi)

    with patch("van_phong.nhan_vien.anthropic.Anthropic", side_effect=tao_client), \
            patch("van_phong.tac_tu.subprocess.run", TienTrinhGia(tien_trinh, out, lenh)):
        if params["kind"] == "kich_ban":
            chay_kich_ban(params, out, kich_ban, goi)
        elif params["kind"] == "bo_tri":
            from van_phong.bo_tri import bo_tri
            dump(out / "bo_tri.json", bo_tri(params["nhan_vat"], params["viec"]))
        elif params["kind"] == "cua":
            from van_phong.cua import cau_hinh_cua
            kq = []
            for env in params["env"]:
                try:
                    kq.append(cau_hinh_cua(thay_env(env, inp), inp / params["goc"]))
                except ValueError as e:
                    kq.append({"loi": str(e)})
            dump(out / "cua.json", ve_input(kq, inp))
        elif params["kind"] == "compose":
            dump(out / "compose.json", tom_tat_compose(params["phan"]))
        elif params["kind"] == "con_song":
            from van_phong import cua as mo_dun_cua
            kich, mo_url = list(params["kich_ban"]), []

            def urlopen_gia(url, timeout=None):
                mo_url.append({"url": url, "timeout": timeout})
                spec = kich.pop(0)
                if spec.get("raise") == "HTTPError":
                    raise urllib.error.HTTPError(url, spec["code"], "lỗi giả", {}, None)
                if spec.get("raise") == "URLError":
                    raise urllib.error.URLError(spec["ly_do"])
                if spec.get("raise") == "TimeoutError":
                    raise TimeoutError("timed out")
                return SimpleNamespace(status=spec.get("status", 200), close=lambda: None)

            with patch("van_phong.cua.urllib.request.urlopen", urlopen_gia):
                dump(out / "con_song.json", [mo_dun_cua.con_song(u) for u in params["url"]])
            dump(out / "mo_url.json", mo_url)
        elif params["kind"] == "chuan_bi_cua":
            from van_phong.cua import chuan_bi_cua
            app_gia = SimpleNamespace(routes=[SimpleNamespace(path="/", name="trang_van_phong")], goi=[])
            with patch("nicegui.app", app_gia):
                cua = chuan_bi_cua(thay_env(params.get("env", {}), inp), inp / params["goc"])
            dump(out / "cua.json", ve_input(cua, inp))
            dump(out / "routes.json", [[r.path, r.name] for r in app_gia.routes])
            dump(out / "dung_server.json", ve_input(app_gia.goi, inp))
        elif params["kind"] == "chon_nhan_vien":
            from van_phong.nhan_vien import chon_nhan_vien
            chon = []
            for env in params["env"]:
                try:
                    nv = chon_nhan_vien(env, thu_muc_viec=out / "viec")
                    chon.append({k: getattr(nv, k) for k in ("ten", "model", "effort", "max_usd", "timeout")
                                 if hasattr(nv, k)})
                except ValueError as e:
                    chon.append({"loi": str(e)})
            dump(out / "chon.json", chon)
        else:
            raise AssertionError(f"kind lạ: {params['kind']}")

    dump(out / "goi.json", goi)
    dump(out / "tao_client.json", so_client["n"])
    dump(out / "lenh.json", lenh)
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

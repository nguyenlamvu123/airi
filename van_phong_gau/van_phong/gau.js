// Bé gấu có hoạt ảnh cho ui.scene của NiceGUI (đối tượng 3D tự viết, xem hinh_gau.py).
//
// Gấu dựng bằng khối cầu, có khớp: thân, đầu (cổ), hai tay (vai), hai chân (hông). Mỗi khung hình tính
// "tư thế đích" theo hành động đang chạy rồi trượt dần tới đó, nên đổi hành động không bị giật.
// Mặt gấu nhìn về -y (phía camera); trục z hướng lên.
//
// Thứ tự ưu tiên hành động: đang đi (di_bo) > lệnh tay (lam, có hạn giây) > đang ở chỗ khác (sofa, máy
// cà phê) > hành động gốc do Python đặt theo việc (dat_hanh_dong). Bật tự sinh hoạt thì gấu rảnh thỉnh
// thoảng tự vươn vai, uống nước, đi pha cà phê, ra sofa.
//
// Mô hình .glb: chỉ đi lại, nhún, nhảy; nếu file có animation clip thì chọn clip theo tên (CLIP).
// window.__van_phong_gau[object_id] = {hanh_dong, x, y, z}: để kiểm bằng Chrome DevTools.
import { THREE, GLTFLoader } from "nicegui-scene";

const loader = new GLTFLoader();
const CLIP = {
  di_bo: ["walk", "run"], nghi: ["idle", "stand"], go_phim: ["typ", "work"], vay_tay: ["wave"],
  nhay_mung: ["jump", "dance", "cheer"], nghi_sofa: ["sit"], ngu_gat: ["sleep", "idle"],
};
// tự sinh hoạt: [hành động, giây] hoặc [điểm, hành động ở đó, giây]
const TU_SINH_HOAT = [
  ["vuon_vai", 4], ["uong_nuoc", 5], ["gai_dau", 3], ["vay_tay", 2.5], ["ngu_gat", 7],
  ["ca_phe", "uong_nuoc", 6], ["sofa", "nghi_sofa", 10],
];
const TOC_DO_DI = 1.5;   // đơn vị/giây

function vat_lieu(mau) {
  return new THREE.MeshPhongMaterial({ color: mau, shininess: 20 });
}
function cau(r, mau, x, y, z, sx = 1, sy = 1, sz = 1) {
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, 24, 16), vat_lieu(mau));
  m.position.set(x, y, z);
  m.scale.set(sx, sy, sz);
  return m;
}
function khop(x, y, z) {
  const g = new THREE.Group();
  g.position.set(x, y, z);
  return g;
}

export default class Gau {
  async create_mesh(mau, la_boss, hanh_dong, url_glb, diem, tu_song) {
    this.goc = new THREE.Group();          // NiceGUI gán object_id cho gốc; click vào mọi phần con đều về đây
    this.hanh_dong_goc = hanh_dong || "nghi";
    this.diem = diem || {};
    this.tu_song = tu_song !== false;
    this.t = 0;
    this.tay = null;                         // lệnh tay {hanh_dong, het}
    this.dich = null;                        // đang đi tới {x, y, toi()}
    this.o_ngoai = null;                     // đang ở sofa / máy cà phê {hanh_dong}
    this.hen_ve = null;                      // lúc tự về bàn
    this.huong = 0;                          // hướng quay đích (0 = nhìn camera)
    this.lan_toi = 6 + Math.random() * 10;   // lần tự sinh hoạt tới
    this.hd_hien = null;
    this.bat_dau_hd = 0;
    this.tu_the = {};
    if (url_glb) await this.dung_glb(url_glb);
    else this.dung_khoi(mau, la_boss);
    return this.goc;
  }

  dung_khoi(mau, la_boss) {
    const sang = new THREE.Color(mau).lerp(new THREE.Color("#ffffff"), 0.4);
    const den = "#111111";
    const than = (this.than = khop(0, 0, 0));
    this.goc.add(than);
    this.chan_t = khop(0.22, 0, 0.34);
    this.chan_p = khop(-0.22, 0, 0.34);
    for (const c of [this.chan_t, this.chan_p]) {
      c.add(cau(0.17, mau, 0, 0, -0.16, 1, 1, 1.25));
      c.add(cau(0.14, sang, 0, -0.08, -0.3, 1, 1.3, 0.6));   // bàn chân
      than.add(c);
    }
    than.add(cau(0.5, mau, 0, 0, 0.68, 1, 0.9, 1.05));        // thân
    than.add(cau(0.32, sang, 0, -0.3, 0.62, 1, 0.45, 1.1));   // bụng
    const dau = (this.dau = khop(0, 0, 1.15));
    than.add(dau);
    dau.add(cau(0.38, mau, 0, 0, 0.22));
    for (const s of [1, -1]) {
      dau.add(cau(0.13, mau, 0.27 * s, 0.02, 0.52));            // tai
      dau.add(cau(0.07, sang, 0.27 * s, -0.06, 0.52, 1, 0.5, 1));
    }
    dau.add(cau(0.16, sang, 0, -0.32, 0.14, 1.1, 0.9, 0.85));   // mõm
    dau.add(cau(0.055, den, 0, -0.46, 0.2));                     // mũi
    this.mat = [];
    if (la_boss) {
      const kinh = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.05, 0.1), vat_lieu(den));
      kinh.position.set(0, -0.35, 0.3);
      dau.add(kinh);
    } else {
      for (const s of [1, -1]) {
        const m = cau(0.045, den, 0.13 * s, -0.34, 0.3);
        this.mat.push(m);
        dau.add(m);
      }
    }
    this.tay_t = khop(0.47, 0, 0.95);
    this.tay_p = khop(-0.47, 0, 0.95);
    for (const t of [this.tay_t, this.tay_p]) {
      t.add(cau(0.13, mau, 0, 0, -0.22, 1, 1, 2.0));
      t.add(cau(0.12, sang, 0, 0, -0.45));                      // bàn tay
      than.add(t);
    }
    const coc = (this.coc = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.07, 0.18, 16), vat_lieu("#ffffff")));
    coc.rotation.x = Math.PI / 2;
    coc.position.set(0, -0.12, -0.5);
    coc.visible = false;
    this.tay_p.add(coc);
  }

  async dung_glb(url) {
    const gltf = await loader.loadAsync(url);
    gltf.scene.rotation.x = Math.PI / 2;     // glTF trục y lên -> z lên
    this.than = khop(0, 0, 0);
    this.than.add(gltf.scene);
    this.goc.add(this.than);
    if (gltf.animations.length) {
      this.mixer = new THREE.AnimationMixer(gltf.scene);
      this.clips = gltf.animations;
    }
  }

  created() {
    let cuoi = performance.now();
    const vong = () => {
      if (this.da_gan && !this.goc.parent) {   // đã bị xoá khỏi cảnh
        if (window.__van_phong_gau) delete window.__van_phong_gau[this.goc.object_id];
        return;
      }
      if (this.goc.parent) this.da_gan = true;
      const bay_gio = performance.now();
      this.cap_nhat(Math.min(0.1, (bay_gio - cuoi) / 1000));
      cuoi = bay_gio;
      requestAnimationFrame(vong);
    };
    requestAnimationFrame(vong);
  }

  // ------------------------------------------------------------------ gọi từ Python (run_method)
  dat_hanh_dong(hd) {
    this.hanh_dong_goc = hd;
    if (hd !== "nghi" && (this.o_ngoai || this.dich)) this.ve_ban();   // có việc thì về bàn
  }
  lam(hd, giay) {
    this.tay = { hanh_dong: hd, het: this.t + giay };
  }
  di_toi(ten_diem, hd, giay) {
    const d = this.diem[ten_diem];
    if (!d || !this.goc.parent) return;
    this.goc.parent.updateMatrixWorld();
    const v = this.goc.parent.worldToLocal(new THREE.Vector3(d[0] + (Math.random() - 0.5) * 1.2, d[1], 0));
    this.tay = null;
    this.o_ngoai = null;
    this.dich = { x: v.x, y: v.y, toi: () => {
      this.o_ngoai = { hanh_dong: hd };
      this.hen_ve = giay ? this.t + giay : null;
    } };
  }
  ve_ban() {
    this.o_ngoai = null;
    this.hen_ve = null;
    this.dich = { x: 0, y: 0, toi: () => {} };
  }
  dat_tu_song(bat) {
    this.tu_song = bat;
  }

  // ------------------------------------------------------------------ mỗi khung hình
  cap_nhat(dt) {
    this.t += dt;
    if (this.tay && this.t > this.tay.het) this.tay = null;
    if (this.hen_ve && this.t > this.hen_ve) this.ve_ban();
    this.tu_sinh_hoat();
    this.di(dt);
    const hd = this.dich ? "di_bo" : this.tay ? this.tay.hanh_dong : this.o_ngoai ? this.o_ngoai.hanh_dong
      : this.hanh_dong_goc;
    if (hd !== this.hd_hien) {
      this.hd_hien = hd;
      this.bat_dau_hd = this.t;
      this.choi_clip(hd);
    }
    this.ap_tu_the(this.tu_the_cho(hd, this.t - this.bat_dau_hd), dt);
    if (this.mixer) this.mixer.update(dt);
    const p = this.goc.position;
    (window.__van_phong_gau ||= {})[this.goc.object_id] = { hanh_dong: hd, x: p.x, y: p.y, z: this.than.position.z };
  }

  tu_sinh_hoat() {
    if (!this.tu_song || this.hanh_dong_goc !== "nghi" || this.tay || this.dich || this.o_ngoai) return;
    if (this.t < this.lan_toi) return;
    this.lan_toi = this.t + 12 + Math.random() * 20;
    const chon = TU_SINH_HOAT[Math.floor(Math.random() * TU_SINH_HOAT.length)];
    if (chon.length === 3) {
      if (this.diem[chon[0]]) this.di_toi(chon[0], chon[1], chon[2]);
    } else this.lam(chon[0], chon[1]);
  }

  di(dt) {
    const p = this.goc.position;
    if (this.dich) {
      const dx = this.dich.x - p.x, dy = this.dich.y - p.y, d = Math.hypot(dx, dy);
      if (d < 0.05) {
        p.x = this.dich.x;
        p.y = this.dich.y;
        const toi = this.dich.toi;
        this.dich = null;
        this.huong = 0;
        toi();
      } else {
        const buoc = Math.min(d, TOC_DO_DI * dt);
        p.x += (dx / d) * buoc;
        p.y += (dy / d) * buoc;
        this.huong = Math.atan2(dx, -dy);    // quay mặt (-y) về hướng đi
      }
    }
    let da = this.huong - this.goc.rotation.z;
    da = Math.atan2(Math.sin(da), Math.cos(da));
    this.goc.rotation.z += da * Math.min(1, dt * 6);
  }

  choi_clip(hd) {
    if (!this.mixer) return;
    const tu = CLIP[hd] || [];
    const clip = this.clips.find((c) => tu.some((k) => c.name.toLowerCase().includes(k))) || this.clips[0];
    if (clip === this.clip_hien) return;
    this.mixer.clipAction(clip).reset().fadeIn(0.3).play();
    if (this.clip_hien) this.mixer.clipAction(this.clip_hien).fadeOut(0.3);
    this.clip_hien = clip;
  }

  // Tư thế theo hành động; t = giây kể từ lúc bắt đầu hành động. Góc tính bằng radian:
  // tay_x âm = giơ tay ra trước/lên; tay_y = nghiêng tay ra ngoài (tay trái âm, tay phải dương); dau_x dương = cúi.
  tu_the_cho(hd, t) {
    const p = { than_z: 0, than_co: 1 + Math.sin(t * 2.2) * 0.015, dau_x: 0, dau_y: 0, dau_z: 0,
      tt_x: 0, tt_y: -0.12, tp_x: 0, tp_y: 0.12, ct_x: 0, cp_x: 0, coc: 0, mat: 1 };
    switch (hd) {
      case "go_phim": {
        const g = Math.sin(t * 16) * 0.14;
        Object.assign(p, { tt_x: -1.2 + g, tp_x: -1.2 - g, tt_y: 0.15, tp_y: -0.15,
          dau_x: 0.28 + Math.sin(t * 3) * 0.04, than_z: Math.abs(Math.sin(t * 8)) * 0.012 });
        break;
      }
      case "chong_cam":
        Object.assign(p, { tp_x: -2.25, tp_y: -0.45, tt_x: -0.9, tt_y: 0.1, dau_y: -0.22,
          dau_x: 0.12 + Math.sin(t * 0.8) * 0.05, dau_z: Math.sin(t * 0.4) * 0.15 });
        break;
      case "vay_tay":
        Object.assign(p, { tp_y: 2.6 + Math.sin(t * 9) * 0.35, dau_z: -0.15, dau_y: 0.1 });
        break;
      case "vuon_vai": {
        const k = 0.5 - 0.5 * Math.cos(t * 2.1);
        Object.assign(p, { tt_x: -2.9 * k, tp_x: -2.9 * k, tt_y: -0.2 * k, tp_y: 0.2 * k,
          than_co: 1 + 0.07 * k, dau_x: -0.25 * k });
        break;
      }
      case "uong_nuoc": {
        const k = Math.max(0, Math.sin(t * 1.8));
        Object.assign(p, { coc: 1, tp_x: -0.5 - 1.9 * k, tp_y: -0.5 * k, dau_x: -0.3 * k });
        break;
      }
      case "gai_dau":
        Object.assign(p, { tp_x: -2.8, tp_y: -0.15 + Math.sin(t * 14) * 0.1, dau_y: 0.2, dau_x: 0.05 });
        break;
      case "ngu_gat": {
        const u = (t % 5) / 5, cui = u < 0.85 ? u / 0.85 : 1 - (u - 0.85) / 0.15;
        Object.assign(p, { dau_x: 0.65 * cui * cui, than_co: 1 + Math.sin(t * 1.2) * 0.02, mat: 0.12 });
        break;
      }
      case "doc_bao_cao":
        Object.assign(p, { tt_x: -1.05, tp_x: -1.05, tt_y: 0.1, tp_y: -0.1,
          dau_x: 0.35 + Math.sin(t * 1.4) * 0.06, dau_z: Math.sin(t * 1.9) * 0.18 });
        break;
      case "di_bo": {
        const w = Math.sin(t * 9);
        Object.assign(p, { ct_x: 0.55 * w, cp_x: -0.55 * w, tt_x: -0.45 * w, tp_x: 0.45 * w,
          than_z: Math.abs(w) * 0.05 });
        break;
      }
      case "nhay_mung": {
        const s = Math.sin(t * 14) * 0.2;
        Object.assign(p, { than_z: 0.35 * Math.max(0, Math.sin(t * 7)), tt_x: -2.8, tp_x: -2.8,
          tt_y: -0.3 - s, tp_y: 0.3 + s, dau_x: -0.2 });
        break;
      }
      case "nghi_sofa":
        Object.assign(p, { than_z: -0.28, ct_x: -1.45, cp_x: -1.45, tt_x: -0.3, tp_x: -0.3,
          dau_x: -0.1, dau_z: Math.sin(t * 0.5) * 0.3 });
        break;
      default:   // "nghi": thở, ngó quanh
        Object.assign(p, { dau_z: Math.sin(t * 0.6) * 0.35, dau_x: Math.sin(t * 0.9) * 0.05,
          tt_y: -0.12 + Math.sin(t * 1.1) * 0.05, tp_y: 0.12 - Math.sin(t * 1.1) * 0.05 });
    }
    if (p.mat === 1 && this.t % 4 < 0.12) p.mat = 0.1;   // chớp mắt
    return p;
  }

  ap_tu_the(dich, dt) {
    const k = Math.min(1, dt * 8), c = this.tu_the;
    for (const [ten, gia_tri] of Object.entries(dich)) c[ten] = ten in c ? c[ten] + (gia_tri - c[ten]) * k : gia_tri;
    this.than.position.z = c.than_z;
    this.than.scale.z = c.than_co;
    if (!this.dau) return;                     // mô hình .glb: không có khớp
    this.dau.rotation.set(c.dau_x, c.dau_y, c.dau_z);
    this.tay_t.rotation.set(c.tt_x, c.tt_y, 0);
    this.tay_p.rotation.set(c.tp_x, c.tp_y, 0);
    this.chan_t.rotation.x = c.ct_x;
    this.chan_p.rotation.x = c.cp_x;
    this.coc.visible = c.coc > 0.5;
    for (const m of this.mat) m.scale.z = c.mat;
  }
}

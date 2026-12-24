// Cánh cửa có bản lề cho ui.scene của NiceGUI (đối tượng 3D tự viết, xem hinh_cua.py).
// Khung gỗ, cánh xoay quanh bản lề mép trái, phía sau cánh là một tấm sáng màu (thấy được khi cửa mở).
// Cửa nằm trong mặt phẳng x–z, mặt trước nhìn về -y (phía camera); mở thì cánh quay ra phía camera.
import { THREE } from "nicegui-scene";

const RONG = 1.4, CAO = 2.4, DAY = 0.12;

function hop(w, d, h, mau, x, y, z) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, d, h), new THREE.MeshPhongMaterial({ color: mau }));
  m.position.set(x, y, z);
  return m;
}

export default class Cua {
  create_mesh(mau, mau_sau) {
    this.goc = new THREE.Group();
    const khung = "#5d4037";
    this.goc.add(hop(0.15, 0.25, CAO + 0.15, khung, -RONG / 2 - 0.075, 0, (CAO + 0.15) / 2));
    this.goc.add(hop(0.15, 0.25, CAO + 0.15, khung, RONG / 2 + 0.075, 0, (CAO + 0.15) / 2));
    this.goc.add(hop(RONG + 0.3, 0.25, 0.15, khung, 0, 0, CAO + 0.075));
    const sau = new THREE.Mesh(new THREE.PlaneGeometry(RONG, CAO), new THREE.MeshBasicMaterial({ color: mau_sau }));
    sau.rotation.x = Math.PI / 2;                 // mặt phẳng đứng, nhìn về -y
    sau.position.set(0, DAY / 2 + 0.01, CAO / 2);
    this.goc.add(sau);
    this.ban_le = new THREE.Group();
    this.ban_le.position.set(-RONG / 2, 0, 0);
    this.goc.add(this.ban_le);
    this.ban_le.add(hop(RONG, DAY, CAO, mau, RONG / 2, 0, CAO / 2));
    const nam = new THREE.Mesh(new THREE.SphereGeometry(0.07, 16, 12), new THREE.MeshPhongMaterial({ color: "#ffca28" }));
    nam.position.set(RONG - 0.18, -DAY / 2 - 0.05, CAO / 2);
    this.ban_le.add(nam);
    this.dich = 0;
    return this.goc;
  }

  created() {
    let cuoi = performance.now();
    const vong = () => {
      if (this.da_gan && !this.goc.parent) return;   // đã bị xoá khỏi cảnh
      if (this.goc.parent) this.da_gan = true;
      const bay_gio = performance.now(), dt = Math.min(0.1, (bay_gio - cuoi) / 1000);
      cuoi = bay_gio;
      this.ban_le.rotation.z += (this.dich - this.ban_le.rotation.z) * Math.min(1, dt * 5);
      requestAnimationFrame(vong);
    };
    requestAnimationFrame(vong);
  }

  mo() {
    this.dich = -1.75;     // quay ra phía camera chừng 100°
  }

  dong() {
    this.dich = 0;
  }
}

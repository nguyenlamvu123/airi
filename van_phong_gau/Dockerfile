# Image của văn phòng gấu (chay.py).
# - Trò chơi lịch sử (repo vir_pet) KHÔNG nằm trong image: docker-compose.yml mount nó vào /app/vir_pet, văn phòng tự tìm
#   thấy vì thư mục đó nằm cạnh /app/van_phong_gau.
# - Claude Code / OpenCode KHÔNG có trong image: trong container chỉ có Giả lập và Claude API (ANTHROPIC_API_KEY).
# - Dữ liệu (SQLite, thư mục việc, kho của NiceGUI) nằm dưới /data, compose mount ./du_lieu vào đó.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=127.0.0.1 \
    PORT=8080 \
    VAN_PHONG_DB=/data/van_phong.db \
    THU_MUC_VIEC=/data/viec \
    NICEGUI_STORAGE_PATH=/data/.nicegui \
    NHAN_VIEN=gia_lap

WORKDIR /app/van_phong_gau
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY chay.py ./
COPY van_phong ./van_phong

# Không chạy bằng root; compose đặt user: bằng uid/gid của người dùng (GAU_UID/GAU_GID) để ghi được du_lieu/ và vir_pet.
USER 1000:1000
CMD ["python", "chay.py"]

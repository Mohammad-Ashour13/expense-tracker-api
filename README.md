# Expense Tracker API (للمدرّس)

باك إند FastAPI + PostgreSQL لتطبيق `flutter_application_2`. الطلاب ما بيلمسوا هاد المجلد؛ بيشوفوا بس **Swagger** (`/docs`) ودليل الـ API (`API_GUIDE.md`).

## تشغيل محلي

```bash
cp .env.example .env
# عبّي القيم السرّية:
sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 24)/; s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 32)/" .env
docker compose up --build -d
```

- Swagger: http://localhost:8000/docs
- فحص: http://localhost:8000/health
- إيقاف: `docker compose down` (البيانات بتضل بالـ volume `db_data`). حذف البيانات كمان: `docker compose down -v`.

التطبيق بيرفض يشتغل إذا `SECRET_KEY` ناقص أو أقل من 32 حرف أو لسا بقيمة المثال (`change-me...`).

## تشغيل تطبيق Flutter ضد الباك

من مجلد `flutter_application_2`:

```bash
flutter run --dart-define=API_BASE_URL=http://localhost:8000     # ويب / سطح المكتب
flutter run --dart-define=API_BASE_URL=https://api.yourdomain.com  # بعد الرفع
```

- بدون `--dart-define`: Android emulator بيستخدم `http://10.0.2.2:8000` وغيره `http://localhost:8000`.
- **Flutter web** بده أصل الصفحة بـ `CORS_ORIGINS` (مثلاً `http://localhost:5000`) ثم `docker compose up -d` لإعادة تشغيل الـ api.
- التوكن بيتخزّن بـ `flutter_secure_storage`. على **Linux desktop** بده `sudo apt install libsecret-1-dev libjsoncpp-dev`، وبدونها التطبيق بيشتغل بس ما بيتذكّر تسجيل الدخول.
- **macOS**: أضفنا إذن الشبكة، لكن `flutter_secure_storage` بده كمان تفعيل *Keychain Sharing* بـ Xcode (لم نختبر macOS/iOS هون).
- الاتصال: `dio` مع interceptor بيضيف `Authorization: Bearer` وبيمسح التوكن لما السيرفر يرجّع 401.

## الرفع على سيرفر Oracle (مباشرة على المنفذ 8000)

ارفع **هالمجلد فقط** (أو الأرشيف `expense_tracker_api.tar.gz` يلي جنبه، وهو بدون `.venv` وبدون `.env`).

```bash
# من جهازك
scp expense_tracker_api.tar.gz ubuntu@<IP-السيرفر>:~
ssh ubuntu@<IP-السيرفر>

# على السيرفر
sudo apt update && sudo apt install -y docker.io docker-compose-v2
sudo usermod -aG docker $USER      # بعدها اطلع وادخل من جديد
tar -xzf expense_tracker_api.tar.gz && cd expense_tracker_api
cp .env.example .env
sed -i "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 24)/; s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 32)/; s/^API_BIND=.*/API_BIND=0.0.0.0/" .env
nano .env                           # اختياري: INVITE_CODE=كود-الصف
docker compose up -d --build
```

**انتبه، نقطتين بيعلّقوا الناس:**
1. `API_BIND=0.0.0.0` لازم، وإلا المنفذ بيضل مفتوح للسيرفر نفسه فقط (الافتراضي `127.0.0.1`).
2. افتح المنفذ بـ Oracle Cloud: **Networking → Virtual Cloud Networks → (شبكتك) → Security Lists (أو NSG) → Add Ingress Rules**: Source `0.0.0.0/0`، TCP، Destination Port `8000`. بدونها ما بيوصل أي طلب من برا. إذا بعد هيك لسا ما اشتغل، افتحه بجدار السيرفر: على Ubuntu `sudo iptables -I INPUT 1 -p tcp --dport 8000 -j ACCEPT && sudo netfilter-persistent save`، وعلى Oracle Linux `sudo firewall-cmd --permanent --add-port=8000/tcp && sudo firewall-cmd --reload`.

جرّب من جهازك:
```bash
curl http://<IP-السيرفر>:8000/health      # {"status":"ok"}
# Swagger: http://<IP-السيرفر>:8000/docs
```
وبالتطبيق: `flutter run --dart-define=API_BASE_URL=http://<IP-السيرفر>:8000`

مفيد: `docker compose logs -f api` (السجل)، و`docker compose ps` (الحالة). لتحديث الكود: ارفع أرشيف جديد، فكّه فوق القديم (الـ `.env` والبيانات بيضلوا)، ثم `docker compose up -d --build`. السيرفرات ARM (Ampere) بتشتغل عادي لأن الصورة بتنبني على السيرفر نفسه.

**تحذير:** على `http://` كلمات السر والتوكن بتمشي **بدون تشفير** على الإنترنت، وصفحات Flutter web المخدّمة بـ https ما بتقدر تتصل بـ http. مناسب للتجريب بالصف، ولاحقاً الأفضل HTTPS (Cloudflare Tunnel تحت، أو Caddy/Nginx مع دومين).

## الرفع (Docker + Cloudflare Tunnel) — HTTPS بدون فتح بورتات

الفكرة: تشغّل `docker compose` على أي جهاز/سيرفر (VPS، لابتوب، Raspberry Pi) وCloudflare Tunnel بيعطيك رابط **HTTPS** عام بدون ما تفتح أي بورت.

1. على VPS فيه Docker: انسخ المجلد، وسوّي `.env` متل فوق.
2. بـ Cloudflare Dashboard: **Zero Trust → Networks → Tunnels → Create tunnel (Cloudflared)**. انسخ الـ token.
3. ضيف Public Hostname للـ tunnel: الدومين `api.yourdomain.com` والخدمة `http://api:8000` (اسم خدمة compose، مو localhost).
4. بالـ `.env`:
   ```
   TUNNEL_TOKEN=<التوكن>
   TRUST_CLOUDFLARE_HEADERS=true
   API_BIND=127.0.0.1
   INVITE_CODE=<كود الصف>      # اختياري بس مفيد
   ```
5. شغّل:
   ```bash
   docker compose --profile tunnel up -d --build
   ```
6. جرّب `https://api.yourdomain.com/docs`.

**ليش HTTPS؟** عبر http كلمات السر والتوكن بتمشي بدون تشفير، وFlutter web المخدّم بـ https ما بيقدر يتصل بـ http. الـ tunnel بيعطيك https جاهز.

**ليش `TRUST_CLOUDFLARE_HEADERS=true`؟** وراء الـ tunnel كل الطلبات بتوصل من حاوية cloudflared، فبدونه الـ rate limiter بيشوف IP واحد للجميع. فعّله فقط إذا الـ API ما بيوصله حدا غير عبر الـ tunnel (لهيك `API_BIND=127.0.0.1`)، وإلا حدا ممكن يزوّر الهيدر.

### Cloudflare Containers (خيار، ما اختبرناه)

بتقدر تشغّل صورة الـ `Dockerfile` على Cloudflare Containers، بس:
- ما في docker-compose، ولازم Worker صغير يوجّه الطلبات، وبده خطة Workers Paid.
- القرص مؤقت، فلازم Postgres **خارجي** (Neon، Supabase...) وتحط رابطه بـ `DATABASE_URL` (الصيغة `postgresql+psycopg://user:pass@host/db`).
- الباك بيقرأ كل إعداداته من متغيرات البيئة، فما بيحتاج تعديل بالكود.

## الأمان — وين انتبهنا
- كل الأسرار من `.env` (مو بالكود) و`.env` مستثنى من git ومن صورة Docker.
- كلمات السر بـ Argon2، توكن JWT (HS256) مع exp/iss/aud.
- كل مستخدم بيشوف مصاريفه بس؛ مصروف غيره بيرجع 404.
- Postgres ما منشر بورته للخارج؛ الـ API بيشتغل كمستخدم non-root.
- Rate limiting بالذاكرة: **شغّل worker واحد** (الافتراضي بالـ Dockerfile). طلاب الصف غالباً وراء IP واحد فالحدود سخية؛ عدّلها من `.env`.
- ما في Alembic: الجداول بتنعمل تلقائياً عند البدء (`create_all`). إذا غيّرت شكل الجداول لاحقاً امسح الـ volume أو أضف migrations.

## تطوير واختبارات

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest --cov=app --cov-report=term-missing
```

الاختبارات بتشتغل على SQLite بالذاكرة (ما بتحتاج Docker).

## ملفات
| ملف | وظيفته |
|---|---|
| `app/main.py` | `create_app()`، CORS، `/health` |
| `app/routers/` | `auth.py` و`expenses.py` |
| `app/models.py`, `app/schemas.py` | جداول وشكل JSON |
| `app/security.py` | هاش كلمات السر + JWT |
| `app/ratelimit.py` | حدود الطلبات |
| `API_GUIDE.md` | دليل الطلاب |

# دليل الـ API للطلاب

الرابط الأساسي (Base URL) بيعطيك إياه المدرّس، مثلاً `https://api.yourdomain.com`.
افتح `BASE_URL/docs` بالمتصفح: هاد **Swagger**، صفحة بتشرح كل endpoint وبتخليك تجرّبه قبل ما تكتب أي كود Flutter.

## جرّب من Swagger (3 خطوات)
1. افتح **POST /auth/register** → *Try it out* → حط إيميل وكلمة سر (8 أحرف على الأقل) → *Execute*.
2. اضغط زر **Authorize** (فوق يمين). بخانة `username` اكتب **الإيميل**، وبـ `password` كلمة السر → *Authorize*.
3. جرّب **/expenses**: ضيف مصروف (POST) ثم اعرضهم (GET).

## الـ Endpoints

| الطريقة | المسار | شو بيعمل | يحتاج تسجيل دخول؟ |
|---|---|---|---|
| POST | `/auth/register` | إنشاء حساب | لا |
| POST | `/auth/login` | تسجيل دخول، بيرجع token | لا |
| GET | `/auth/me` | معلومات حسابي | نعم |
| GET | `/expenses` | قائمة مصاريفي | نعم |
| POST | `/expenses` | إضافة مصروف | نعم |
| GET | `/expenses/{id}` | مصروف واحد | نعم |
| PUT | `/expenses/{id}` | تعديل مصروف (كل الحقول) | نعم |
| DELETE | `/expenses/{id}` | حذف مصروف | نعم |

"يحتاج تسجيل دخول" يعني لازم تبعت الهيدر: `Authorization: Bearer <access_token>`

## شكل الـ JSON

### التسجيل — `POST /auth/register`  (JSON)
```json
{ "email": "student@example.com", "password": "password123" }
```
إذا المدرّس فعّل كود الصف، ضيف: `"invite_code": "..."`.
الرد `201`: `{ "id": "…", "email": "student@example.com" }`

### الدخول — `POST /auth/login`  (**form مو JSON!**)
`Content-Type: application/x-www-form-urlencoded`
```
username=student@example.com&password=password123
```
الرد `200`:
```json
{ "access_token": "eyJ...", "token_type": "bearer" }
```
بالـ Flutter مع حزمة `http`: مرّر `body: {'username': email, 'password': password}` (Map) وما تعمل `jsonEncode`، فهيك بتنبعت كـ form تلقائياً.

### المصروف (Expense)
```json
{
  "id": "7f9e2e68-7b64-4e97-8c28-ba6ecd1f8d9b",
  "title": "Cinema",
  "amount": 15.69,
  "date": "2026-03-01",
  "category": "leisure"
}
```
| الحقل | النوع | قيود |
|---|---|---|
| `id` | نص (UUID) | بيولّده السيرفر، ما تبعته عند الإضافة |
| `title` | نص | 1 إلى 50 حرف |
| `amount` | رقم | أكبر من 0 (بيتقرّب لمنزلتين) |
| `date` | نص `YYYY-MM-DD` | تاريخ فقط بدون وقت |
| `category` | نص | وحدة من: `food` `travel` `leisure` `work` |

بالـ Dart: `category.name` بيعطيك النص الصحيح، و`DateTime` بتحوّله لتاريخ بـ `date.toIso8601String().split('T').first`.

### فلاتر القائمة — `GET /expenses`
اختيارية: `?category=food&date_from=2026-01-01&date_to=2026-03-31&limit=50&offset=0`
(الافتراضي `limit=200`، والحد الأقصى 500). الترتيب: الأحدث أولاً.

## الأخطاء
الرد بيجي دايماً `{"detail": ...}`:

| الكود | معناه |
|---|---|
| `401` | ما في token أو منتهي أو غلط، أو إيميل/كلمة سر غلط عند الدخول → ارجع سجّل دخول |
| `403` | كود الصف غلط (عند التسجيل) |
| `404` | المصروف مو موجود (أو مو إلك) |
| `409` | الإيميل مسجّل من قبل |
| `422` | بيانات غير صحيحة؛ `detail` قائمة فيها اسم الحقل والمشكلة |
| `429` | طلبات كتير بوقت قصير، استنى شوي |

## نصائح لتطبيق Flutter
- **Android emulator**: `localhost` يعني الـ emulator نفسه! للوصول لجهازك استخدم `http://10.0.2.2:8000`.
- **جوال حقيقي**: استخدم رابط `https://` العام اللي بيعطيك إياه المدرّس.
- أضف `android.permission.INTERNET` بـ `AndroidManifest.xml` الرئيسي، وإلا الاتصال ما بيشتغل بنسخة الـ release.
- خزّن الـ `access_token` بعد الدخول، وابعته بكل طلب بالهيدر `Authorization`.
- مو لازم تخزّن الـ `id`: خد المصروف يلي رجع من السيرفر واستخدم `id` تبعه.

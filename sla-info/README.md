# slainfo

از سند Scribus (`.sla` یا `.sla.gz`) دو گزارش می‌سازد که برای دادن به هوش مصنوعی مناسب‌اند:

- `name.report.md`
- `name.report.json`

پیش‌نیاز: `pkg install python` (خود Scribus لازم نیست)

## استفاده

```sh
slainfo book.sla                 # هر دو گزارش، کنار فایل
slainfo book.sla -o reports/     # در پوشهٔ دیگر
slainfo book.sla -c md           # ساخت فایل‌ها + کپی (یا json)
slainfo book.sla -p md           # فقط چاپ
slainfo book.sla -n              # بدون متن سند
```

برای کپی: `pkg install termux-api` و برنامهٔ Termux:API.

## محتوا

مشخصات سند، لایه‌ها، Master Pageها، صفحه‌ها و همهٔ اشیا با مکان و اندازه (mm)،
متن به تفکیک پاراگراف و استایل (فریم‌های متصل یک بار)، جدول‌ها، استایل‌ها، فونت‌ها،
رنگ‌ها و ایرادهای احتمالی (تصویر گمشده، PPI پایین، فریم خالی و ...).

تصویرها نسبت به پوشهٔ فایل `.sla` جستجو می‌شوند؛ اگر پوشهٔ تصویرها را همراه سند
نیاورده باشید، «پیدا نشد» گزارش می‌شود. سرریز متن (Overflow) قابل تشخیص نیست.

آزمایش‌شده با فایل Scribus 1.6.1.

تست: `python -m unittest discover -s tests` (داخل پوشهٔ `sla-info`)

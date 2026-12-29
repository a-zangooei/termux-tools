# i.dotx

از یک قالب Word (`.dotx` یا `.docx`) دو گزارش می‌سازد:

- `name.report.md` برای انسان
- `name.report.json` برای ابزار و مدل‌ها

پیش‌نیاز: `pkg install python`

## استفاده

```sh
i.dotx template.dotx                 # هر دو گزارش، کنار فایل
i.dotx template.dotx -o reports/     # در پوشهٔ دیگر
i.dotx template.dotx -f md           # فقط Markdown (یا json)
i.dotx template.dotx -c md           # ساخت فایل‌ها + کپی گزارش Markdown
i.dotx template.dotx -c json         # کپی JSON
i.dotx template.dotx -p md           # فقط چاپ، بدون ساخت فایل
```

برای کپی در کلیپ‌بورد: `pkg install termux-api` و نصب برنامهٔ **Termux:API** (از همان منبعی که Termux را نصب کرده‌اید).

## محتوای گزارش

ساختار فایل و مشخصات آن، تنظیمات صفحه و سرصفحه/پاصفحه (هر بخش)، پیش‌فرض‌ها، تنظیمات و تم،
فونت‌ها و پوشش نویسه‌های فارسی در فونت جاسازی‌شده، استایل‌ها با ویژگی‌های ارث‌رسیده،
فهرست‌ها (Numbering)، محتوای نمونه، ایرادهای احتمالی و چک‌لیست.

JSON کامل‌تر است (همهٔ استایل‌ها و همهٔ پاراگراف‌ها). ایرادها و چک‌لیست تشخیص خودکارند
و جای بازبینی در Word را نمی‌گیرند.

تست: `python -m unittest discover -s tests` (داخل پوشهٔ `i.dotx`)

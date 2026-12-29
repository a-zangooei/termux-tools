# termux-tools

ابزارهای کوچک برای راحت‌تر کردن کارها در Termux. هر ابزار در پوشهٔ خودش است.

| ابزار | مخفف | کار |
|---|---|---|
| [stt](stt/) | `stt` | آماده‌سازی فایل صوتی/ویدئویی برای مدل‌های STT |
| [md2word](md2word/) | `md2w` | تبدیل Markdown به Word با استایل‌های قالب |
| [i.dotx](i.dotx/) | `i.dotx` | گزارش Markdown و JSON از قالب Word |
| [i.sla](i.sla/) | `i.sla` | گزارش Markdown و JSON از سند Scribus |

**نام‌گذاری:** ابزارهای گزارش (تبدیل یک قالب فایل به Markdown و JSON) به شکل `i.<format>` نام دارند (`i` مخفف info)؛ پوشه و دستور هم‌نام‌اند و بستهٔ پایتون `i_<format>` است.

## نصب

```sh
pkg install git zsh python ffmpeg pandoc
git clone https://github.com/a-zangooei/termux-tools ~/termux-tools
bash ~/termux-tools/install.sh
source ~/.zshrc
```

اگر مخزن خصوصی است، قبل از `clone` باید دسترسی GitHub را تنظیم کنید.
برای به‌روزرسانی: `git -C ~/termux-tools pull` و سپس `source ~/.zshrc`.

## تکمیل با Tab

بعد از نام ابزار `-` بزنید تا flagها خودکار (بدون Tab) فهرست شوند؛ مقدارها (مثل فرمت‌ها) و فایل‌ها هم تکمیل می‌شوند.

## افزودن ابزار جدید

1. یک پوشه بسازید، مثلاً `mytool/`، و اسکریپت و `README.md` را داخلش بگذارید.
2. فایل `mytool/alias.zsh` (تابع به‌جای alias، تا تکمیل Tab کار کند):

   ```zsh
   unalias mt 2>/dev/null
   functions[mt]="python ${(q)0:A:h}/mytool.py \"\$@\""
   ```

3. فایل تکمیل `mytool/_mt`:

   ```zsh
   #compdef mt
   _arguments '--flag[توضیح]' '*:file:_files'
   ```

4. یک ردیف به جدول بالا و یک مورد به `tests/test_completions.py` اضافه کنید.

`install.sh` را دوباره اجرا نکنید؛ `source ~/.zshrc` کافی است.

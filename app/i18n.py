"""Application messages. Qt's native file/print dialogs follow the operating system."""
from pathlib import Path
from PyQt6.QtCore import QTranslator, QLibraryInfo, QLocale
from PyQt6.QtWidgets import QApplication

LANGUAGES = {"ru": "Русский", "en": "English", "uz": "O‘zbekcha"}
_language = "ru"
_MESSAGES = """
Центр восстановления|Recovery center|Tiklash markazi
Восстановить|Restore|Tiklash
Откат замены|Roll back replacement|Almashtirishni bekor qilish
Конфликты|Conflicts|Ziddiyatlar
Основа|Base|Asos
Локально|Local|Mahalliy
На диске|On disk|Diskda
Вставить выделение|Insert selection|Tanlanganini qo‘yish
Результат в новой вкладке|Result in a new tab|Natija yangi varaqda
Скрытые символы|Show whitespace|Yashirin belgilar
Кодировка и переносы|Encoding and line endings|Kodlash va satr oxiri
Нормализовать|Normalize|Birxillashtirish
Редакция и активация|Edition and activation|Nashr va faollashtirish
Сборка|Build|Yig‘ma
Диагностика|Diagnostics|Diagnostika
Палитра команд|Command palette|Buyruqlar ro‘yxati
Руководство|User guide|Qo‘llanma
Проект|Project|Loyiha
Документ|Document|Hujjat
Анализ|Analysis|Tahlil
Открыть руководство?|Open guide?|Qo‘llanma ochilsinmi?
Перезапустите программу.|Restart the application.|Dasturni qayta ishga tushiring.
Активация|Activate|Faollashtirish
Недопустимое сочетание|Invalid shortcut|Noto‘g‘ri tugmalar
Уже используется|Already in use|Band
Сбросить сочетания?|Reset shortcuts?|Tugmalar tiklansinmi?
Изменить сочетание|Change shortcut|Tugmalarni o‘zgartirish
Сбросить сочетания|Reset shortcuts|Tugmalarni tiklash
Добавить папку|Add folder|Jild qo‘shish
Папки проекта|Project folders|Loyiha jildlari
Сохранить проект|Save project|Loyihani saqlash
Открыть проект|Open project|Loyihani ochish
Предыдущий проект|Previous project|Oldingi loyiha
Найти файл|Find file|Fayl izlash
Открыть справа|Open on right|O‘ngda ochish
Перенести вправо|Move right|O‘ngga ko‘chirish
Вернуть влево|Return to left|Chapga qaytarish
Фокус|Focus mode|Diqqat rejimi
Следующее совпадение|Select next occurrence|Keyingi moslik
Пропустить совпадение|Skip occurrence|Moslikni o‘tkazish
Убрать курсор|Remove cursor|Kursorni olib tashlash
Прямоугольное выделение|Column selection|Ustun bo‘ylab tanlash
Строки вверх|Move lines up|Satrlarni yuqoriga ko‘chirish
Строки вниз|Move lines down|Satrlarni pastga ko‘chirish
Дублировать строки|Duplicate lines|Satrlarni nusxalash
Увеличить отступ|Indent|Chekinishni oshirish
Уменьшить отступ|Outdent|Chekinishni kamaytirish
Верхний регистр|Uppercase|Katta harflar
Нижний регистр|Lowercase|Kichik harflar
Шаблоны|Snippets|Namunalar
Выделение в шаблон|Save selection as snippet|Tanlovni namuna qilib saqlash
Экспорт шаблонов|Export snippets|Namunalarni eksport qilish
Импорт шаблонов|Import snippets|Namunalarni import qilish
Структура документа|Document outline|Hujjat tuzilishi
Свернуть блок|Toggle fold|Blokni yig‘ish
Раскрыть всё|Unfold all|Barchasini yoyish
Экспорт Markdown|Export Markdown|Markdown eksporti
Орфография|Check spelling|Imloni tekshirish
Загрузить словарь|Load dictionary|Lug‘at yuklash
Предыдущая структура|Last valid outline|Oxirgi to‘g‘ri tuzilish
Добавить в словарь?|Add to dictionary?|Lug‘atga qo‘shilsinmi?
Без пробелов|Ignore whitespace|Bo‘shliqlarni hisobga olmaslik
Сравнение устарело|Comparison is stale|Taqqoslash eskirgan
Перенести блок|Apply block|Blokni qo‘llash
Включить локальный Git?|Enable local Git?|Mahalliy Git yoqilsinmi?
Журнал и поиск|Log viewer and search|Jurnalni ko‘rish va izlash
Большая таблица CSV|Paged CSV|Sahifalangan CSV
Сравнить по блокам|Compare by block|Bloklar bo‘yicha taqqoslash
Состояние Git|Git status|Git holati
История Git|Git history|Git tarixi
Отключить Git|Disable Git|Gitni o‘chirish
Исключения|Exclusions|Istisnolar
Маски из корня без отрицаний|Root patterns, no negations|Asosiy jild andozalari, inkorsiz
Запросы|Saved searches|Saqlangan so‘rovlar
Имя|Name|Nomi
Сохранить запрос|Save search|So‘rovni saqlash
Папки через |Folders separated by|Jild ajratgichi
Отключить расширение?|Disable extension?|Kengaytma o‘chirilsinmi?
Индекс устарел|Outdated index|Indeks eskirgan
Следить|Follow tail|Oxirini kuzatish
Назад|Back|Orqaga
Байт|Byte|Bayt
Экспорт выделения|Export selection|Tanlovni eksport qilish
Фильтр страницы|Filter page|Sahifani filtrlash
Путь недоступен|Path unavailable|Manzil mavjud emas
Файл изменён. Открыть заново?|File changed. Reopen?|Fayl o‘zgardi. Qayta ochilsinmi?
Столбцы|Columns|Ustunlar
Выделите диапазон|Select a range|Oraliqni tanlang
Файл|File|Fayl
Новый|New|Yangi
Открыть…|Open…|Ochish…
Открыть в кодировке…|Open with encoding…|Kodlashni tanlab ochish…
Недавние документы|Recent documents|Oxirgi hujjatlar
Список пуст|No recent files|Ro‘yxat bo‘sh
Очистить список|Clear list|Ro‘yxatni tozalash
Сохранить|Save|Saqlash
Сохранить как…|Save as…|Boshqa nom bilan saqlash…
Сохранить как UTF-8…|Save as UTF-8…|UTF-8 formatida saqlash…
Сохранить всё|Save all|Barchasini saqlash
Новая вкладка|New tab|Yangi varaq
Закрыть вкладку|Close tab|Varaqni yopish
Закрыть остальные|Close other tabs|Qolgan varaqlarni yopish
Вернуть закрытую вкладку|Reopen closed tab|Yopilgan varaqni qayta ochish
Дублировать|Duplicate|Nusxasini yaratish
Копировать путь|Copy path|Fayl yo‘lini nusxalash
Открыть папку|Open folder|Jildni ochish
Автосохранение|Autosave|Avtomatik saqlash
Интервал автосохранения…|Autosave interval…|Saqlash oralig‘i…
Открывать прежние файлы при запуске|Reopen files on startup|Ishga tushganda oldingi fayllarni ochish
Восстановить черновик…|Open draft…|Qoralamani tiklash…
Открыть резервную копию…|Open backup…|Zaxira nusxani ochish…
Аварийное восстановление…|Crash recovery…|Hujjatlarni tiklash…
Очистить локальные копии…|Clear local copies…|Mahalliy nusxalarni tozalash…
Предпросмотр печати…|Print preview…|Chop etishni ko‘rib chiqish…
Экспорт в PDF…|Export to PDF…|PDF formatida saqlash…
Печать…|Print…|Chop etish…
Выход|Exit|Chiqish
Правка|Edit|Tahrir
Отменить|Undo|Bekor qilish
Повторить|Redo|Qaytarish
Вырезать|Cut|Kesish
Копировать|Copy|Nusxalash
Вставить|Paste|Joylash
Выделить всё|Select all|Barchasini tanlash
Найти|Find|Topish
Найти…|Find…|Topish…
Заменить…|Replace…|Almashtirish…
Найти далее|Find next|Keyingisini topish
Найти ранее|Find previous|Oldingisini topish
Искать во всех вкладках|Search all tabs|Barcha varaqlarda qidirish
Перейти к строке…|Go to line…|Satrga o‘tish…
Номер строки|Line number|Satr raqami
Формат|Format|Format
Перенос строк|Word wrap|Satrlarni o‘rash
Шрифт…|Font…|Shrift…
Тема|Theme|Mavzu
Системная|System|Tizim
Светлая|Light|Yorug‘
Тёмная|Dark|Qorong‘i
Синяя|Blue|Ko‘k
Вид|View|Ko‘rinish
Увеличить|Zoom in|Kattalashtirish
Уменьшить|Zoom out|Kichraytirish
Сбросить масштаб|Reset zoom|Masshtabni tiklash
Во весь экран|Full screen|To‘liq ekran
Инструменты|Tools|Asboblar
Статистика|Statistics|Statistika
Вставить дату и время|Insert date and time|Sana va vaqtni kiritish
Настройки…|Settings…|Sozlamalar…
Справка|Help|Yordam
О программе|About|Dastur haqida
Лицензионное соглашение…|License agreement…|Litsenziya shartnomasi…
Лицензионное соглашение|License agreement|Litsenziya shartnomasi
Лицензия исходного кода|Source code license|Manba kodi litsenziyasi
Текст лицензии|License text|Litsenziya matni
Не удалось прочитать LICENSE.txt. Проверьте комплектность поставки.|Cannot read LICENSE.txt. Check your installation.|LICENSE.txt fayli ochilmadi. O‘rnatishni tekshiring.
Исходное уведомление хранится в NOTICE.txt. У Qt и PyQt6 свои лицензии.|The original notice is in NOTICE.txt. Qt and PyQt6 have separate licenses.|Asl xabarnoma NOTICE.txt faylida. Qt va PyQt6 alohida litsenziyalarga ega.
Скопировать|Copy|Nusxalash
Скопировано|Copied|Nusxalandi
Закрыть|Close|Yopish
Выбор шрифта|Choose font|Shriftni tanlash
Пример шрифта|Font sample|Shrift namunasi
Применить|Apply|Qo‘llash
Шрифт|Font|Shrift
Выберите размер от 1 до 512 пунктов.|Choose a size from 1 to 512 points.|1 dan 512 gacha o‘lchamni tanlang.
Интервал в минутах|Interval in minutes|Oraliq (daqiqa)
Текстовый редактор на Python и PyQt6|Text editor built with Python and PyQt6|Python va PyQt6 asosidagi matn muharriri
Горячие клавиши|Keyboard shortcuts|Tezkor tugmalar
Статистика документа|Document statistics|Hujjat statistikasi
Строк|Lines|Satrlar
Слов|Words|So‘zlar
Символов|Characters|Belgilar
Без пробельных символов|Excluding whitespace|Bo‘sh joylarsiz
Стр.|Ln|Satr
Столб.|Col|Ustun
мин|min|daq
Автосохранение выкл.|Autosave off|Avtosaqlash o‘chiq
Новый документ|New document|Yangi hujjat
Сохранение|Save changes|Saqlash
Сохранить изменения в документе «{}»?|Save changes to “{}”?|«{}» hujjatidagi o‘zgarishlar saqlansinmi?
Закрыть без сохранения настроек?|Close without saving settings?|Sozlamalarni saqlamasdan yopilsinmi?
Очистка копий|Clear copies|Nusxalarni tozalash
Удалить резервные копии, черновики и аварийные снимки? Открытые документы сохранятся.|Delete backups, drafts and recovery snapshots? Open documents will stay open.|Zaxira nusxalar, qoralamalar va tiklash fayllari o‘chirilsinmi? Ochiq hujjatlar qoladi.
Локальные копии очищены|Local copies cleared|Mahalliy nusxalar tozalandi
Не удалось очистить копии|Could not clear copies|Nusxalarni tozalab bo‘lmadi
Не удалось сохранить настройки|Cannot save settings|Sozlamalarni saqlab bo‘lmadi
Сессия недоступна. Загружены стандартные настройки.|Session unavailable. Defaults loaded.|Seans mavjud emas. Standart sozlamalar yuklandi.
Не удалось восстановить файлов — {}|Files not restored — {}|Tiklanmagan fayllar — {}
Есть аварийные черновики. Файл → Восстановить черновик…|Drafts available. File → Open draft…|Qoralamalar mavjud. Fayl → Qoralamani tiklash…
Открыть копию как новый документ|Open a copy as a new document|Nusxani yangi hujjat sifatida ochish
Резервные копии|Backups|Zaxira nusxalar
Черновики|Drafts|Qoralamalar
Не удалось прочитать копию|Cannot read copy|Nusxani o‘qib bo‘lmadi
Не удалось убрать черновик|Cannot remove draft|Qoralamani o‘chirib bo‘lmadi
Ошибка автосохранения|Autosave failed|Avtomatik saqlash xatosi
Кодировка файла|File encoding|Fayl kodlashi
Открыть|Open|Ochish
Обычный файл не найден — {}|Regular file not found — {}|Oddiy fayl topilmadi — {}
Не удалось открыть файл|Cannot open file|Faylni ochib bo‘lmadi
Сохранено|Saved|Saqlandi
Не удалось сохранить файл|Cannot save file|Faylni saqlab bo‘lmadi
Этот путь открыт в другой вкладке. Выберите другое имя.|This file is open in another tab. Choose a different name.|Fayl boshqa varaqda ochiq. Boshqa nom tanlang.
Путь не является обычным файлом — {}|Not a regular file — {}|Oddiy fayl emas — {}
Файл изменён или удалён вне редактора. Сохраните копию под другим именем.|File changed or deleted outside the editor. Save a copy under another name.|Fayl tashqarida o‘zgargan yoki o‘chirilgan. Nusxasini boshqa nom bilan saqlang.
Новые символы не помещаются в {}. Сохраните как UTF-8.|Some characters cannot be encoded as {}. Save as UTF-8.|Ayrim belgilar {} kodlashiga mos emas. UTF-8 sifatida saqlang.
Файл изменился во время записи. Сохраните отдельную копию.|File changed during save. Save a separate copy.|Saqlash paytida fayl o‘zgardi. Alohida nusxa saqlang.
Не удалось напечатать документ|Printing failed|Chop etib bo‘lmadi
Не удалось создать PDF|PDF export failed|PDF yaratib bo‘lmadi
Недопустимый путь PDF|Choose a separate PDF file|PDF uchun alohida fayl tanlang
Неполная запись файла {}. Оригинал не заменён.|Incomplete write to {}. Original preserved.|{} to‘liq yozilmadi. Asl fayl saqlandi.
Неизвестная кодировка|Unknown encoding|Noma’lum kodlash
Обнаружены нулевые байты. Файл не открыт как текст.|Null bytes detected. Cannot open as text.|Nol baytlar topildi. Matn sifatida ochilmadi.
Текстовые файлы|Text files|Matn fayllari
Все файлы|All files|Barcha fayllar
Текст для поиска|Search text|Qidiruv matni
Назад|Previous|Oldingi
Учитывать регистр|Match case|Katta-kichik harflar
Целые слова|Whole words|Butun so‘zlar
Все вкладки|All tabs|Barcha varaqlar
Новый текст|Replacement|Yangi matn
Заменить|Replace|Almashtirish
Заменить все|Replace all|Barchasini almashtirish
Заменить во всех вкладках?|Replace in all tabs?|Barcha varaqlarda almashtirilsinmi?
Текст не найден|No matches|Topilmadi
Выполнено замен — {}|Replacements — {}|Almashtirishlar — {}
Совпадений|Matches|Mosliklar
Настройки|Settings|Sozlamalar
Общие|General|Umumiy
Язык интерфейса|Interface language|Interfeys tili
Оформление|Appearance|Ko‘rinish
Показывать панель инструментов|Show toolbar|Asboblar panelini ko‘rsatish
Показывать номера строк|Show line numbers|Satr raqamlarini ko‘rsatish
Ширина табуляции|Tab width|Tabulyatsiya kengligi
Файлы|Files|Fayllar
Запоминать недавние документы|Remember recent documents|Oxirgi hujjatlarni eslab qolish
Строки в новых документах|New document line endings|Yangi hujjatlarda satr oxiri
Восстановление|Recovery|Tiklash
Автоматически сохранять изменения в оригинал|Autosave changes to the original file|O‘zgarishlarni asl faylga avtomatik saqlash
Аварийные копии каждые 10 секунд|Recovery copies every 10 seconds|Har 10 soniyada tiklash nusxalari
Снимки хранятся локально без шифрования. После сбоя редактор предложит открыть их как отдельные документы.|Snapshots are stored locally without encryption. After a crash you can reopen them as separate documents.|Nusxalar qurilmada shifrlanmasdan saqlanadi. Nosozlikdan keyin ularni alohida hujjat sifatida ochish mumkin.
По умолчанию|Defaults|Standart
Отмена|Cancel|Bekor qilish
Открыть найденные копии в новых вкладках? Количество — {}|Open recovered copies in new tabs? Found — {}|Tiklash nusxalari yangi varaqlarda ochilsinmi? Soni — {}
Нет аварийных копий|No recovery copies|Tiklash nusxalari yo‘q
Ошибка восстановления|Recovery error|Tiklash xatosi
Ошибка создания аварийной копии|Cannot write recovery copy|Tiklash nusxasini yozib bo‘lmadi
Восстановлено|Recovered|Tiklandi
Не удалось удалить копию|Cannot remove copy|Nusxani o‘chirib bo‘lmadi
Неправильный формат копии|Invalid recovery file|Tiklash fayli formati noto‘g‘ri
Вкладка закрыта|Tab closed|Varaq yopildi
Нет закрытых вкладок|No closed tabs|Yopilgan varaqlar yo‘q
Закройте другой экземпляр TextEditor и повторите попытку.|Close the other TextEditor instance and try again.|TextEditor dasturining boshqa nusxasini yoping va qayta urinib ko‘ring.
JSON корректен|Valid JSON|JSON to‘g‘ri
Безопасный режим|Safe mode|Xavfsiz rejim
Вкл. / выкл.|Enable / disable|Yoqish / o‘chirish
Вкладок — {}. Совпадений — {}|Tabs — {}. Matches — {}|Varaqlar — {}. Mosliklar — {}
Восстановление и откат из файла|Repair or roll back from a file|Fayldan tiklash yoki eski versiyaga qaytish
Выберите папку и укажите запрос.|Choose a folder and enter a query.|Jildni tanlang va so‘rovni kiriting.
Два окна по вертикали|Stack views|Ustma-ust ko‘rinish
Два окна рядом|Side-by-side views|Yonma-yon ko‘rinish
Двойной щелчок открывает совпадение.|Double-click a match to open it.|Ochish uchun ikki marta bosing.
До|Before|Oldin
Добавить|Add|Qo‘shish
Закрепить вкладку|Pin tab|Varaqni mahkamlash
Закройте открытые файлы перед заменой в папке.|Close the matching files before replacing them on disk.|Almashtirishdan avval tegishli fayllarni yoping.
Закрыть редактор и запустить установщик?|Close the editor and run setup?|Muharrir yopilib, o‘rnatish boshlansinmi?
Записать изменения на диск? Файлов — {}|Write changes to disk? Files — {}|Diskka yozilsinmi? Fayllar — {}
Запуск|Run|Ishga tushirish
Импорт настроек…|Import settings…|Sozlamalarni import qilish…
История версий|Version history|Versiyalar tarixi
Модули получают только выбранные тексты. API 1.|Modules receive only the requested texts. API 1.|Modullarga faqat tanlangan matnlar beriladi. API 1.
Модуль остановлен|Module stopped|Modul to‘xtatildi
Нет ключа издателя. Используйте сборку build_signed.bat.|Missing publisher key. Build with build_signed.bat.|Nashriyot kaliti yo‘q. build_signed.bat bilan yig‘ing.
Нет сохранённых версий.|No saved versions.|Saqlangan versiyalar yo‘q.
Новой версии нет.|No newer version.|Yangiroq versiya yo‘q.
Обновления и восстановление|Updates and recovery|Yangilash va tiklash
Отключено|Disabled|O‘chirilgan
Открепить вкладку|Unpin tab|Varaqni bo‘shatish
Открыть папку…|Open folder…|Jildni ochish…
Отменить свои правки и перечитать файл?|Discard your changes and reload the file?|O‘zgarishlar bekor qilinib, fayl qayta ochilsinmi?
Ошибка|Error|Xato
Пакет повреждён.|Package is damaged.|Paket buzilgan.
Панель папок|Folders pane|Jildlar paneli
Папка|Folder|Jild
Перечитать|Reload|Qayta o‘qish
Повторите поиск.|Search again.|Qayta qidiring.
Подпись недействительна.|Invalid signature.|Imzo haqiqiy emas.
Поиск в папке…|Search in folder…|Jilddan qidirish…
Поиск…|Searching…|Qidirilmoqda…
Получить и проверить пакет?|Fetch and verify the package?|Paket olinsin va tekshirilsinmi?
После|After|Keyin
Поставить или снять закладку|Toggle bookmark|Xatcho‘pni qo‘yish yoki olish
Предпросмотр Markdown|Markdown preview|Markdown ko‘rinishi
Предпросмотр замен|Preview replacements|Almashtirishlarni ko‘rish
Предыдущая закладка|Previous bookmark|Oldingi xatcho‘p
Проверено.|Verified.|Tekshirildi.
Проверить JSON|Validate JSON|JSON tekshirish
Проверить локальный выпуск|Check a local release|Mahalliy versiyani tekshirish
Проверить по HTTPS|Check via HTTPS|HTTPS orqali tekshirish
Проверка запускается только вручную.|Checks only run on request.|Faqat so‘rov bo‘yicha tekshiriladi.
Пропущено|Skipped|O‘tkazib yuborildi
Различий нет|No differences|Farq yo‘q
Расширения|Extensions|Kengaytmalar
Следующая закладка|Next bookmark|Keyingi xatcho‘p
Слишком много совпадений. Уточните запрос.|Too many matches. Narrow your search.|Mosliklar juda ko‘p. So‘rovni aniqlashtiring.
Сначала открепите вкладку.|Unpin the tab first.|Avval varaqni bo‘shating.
Сначала сохраните файл.|Save the file first.|Avval faylni saqlang.
Сортировка по возрастанию|Sort ascending|O‘sish tartibida
Сортировка по убыванию|Sort descending|Kamayish tartibida
Сохранить копию|Save a copy|Nusxasini saqlash
Сравнить|Compare|Taqqoslash
Строка|Line|Satr
Строки|Lines|Satrlar
Таблица CSV|CSV table|CSV jadvali
Только чтение|Read only|Faqat o‘qish
Убрать пробелы в конце строк|Trim trailing spaces|Satr oxiridagi bo‘sh joylarni olib tashlash
Удалить|Remove|Olib tashlash
Удалить дубликаты|Remove duplicate lines|Takroriy satrlarni o‘chirish
Удалить пустые строки|Remove empty lines|Bo‘sh satrlarni o‘chirish
Файл изменён или удалён вне редактора.|The file was changed or deleted outside the editor.|Fayl boshqa dasturda o‘zgartirilgan yoki o‘chirilgan.
Хранить версии при сохранении|Keep versions on save|Saqlashda versiyalarni saqlab borish
Экспорт настроек…|Export settings…|Sozlamalarni eksport qilish…
"""
CATALOG = {ru: {"en": en, "uz": uz} for ru, en, uz in
           (row.split("|") for row in _MESSAGES.strip().splitlines())}


def t(source, *args):
    text = CATALOG.get(source, {}).get(_language, source)
    return text.format(*args) if args else text


class UzbekQt(QTranslator):
    labels = {
        "Yes": "Ha", "No": "Yo‘q", "Cancel": "Bekor qilish", "Close": "Yopish",
        "Apply": "Qo‘llash", "Save": "Saqlash", "Open": "Ochish", "Help": "Yordam",
        "Font": "Shrift", "Font style": "Uslub", "Size": "O‘lcham",
        "Strikeout": "Ustidan chizish", "Underline": "Tagiga chizish",
        "Any": "Barchasi", "Effects": "Effektlar", "Sample": "Namuna", "Writing System": "Yozuv tizimi",
        "Undo": "Bekor qilish", "Redo": "Qaytarish", "Cut": "Kesish",
        "Copy": "Nusxalash", "Paste": "Joylash", "Delete": "O‘chirish",
        "Select All": "Barchasini tanlash", "Print": "Chop etish",
        "Page Setup": "Sahifa sozlamalari", "Print Preview": "Chop etish ko‘rinishi",
        "Next page": "Keyingi sahifa", "Previous page": "Oldingi sahifa",
        "Zoom in": "Kattalashtirish", "Zoom out": "Kichraytirish"
    }

    def isEmpty(self):
        return False

    def translate(self, context, sourceText, disambiguation=None, n=-1):
        return self.labels.get((sourceText or "").replace("&", ""))


def use_language(code):
    global _language
    app = QApplication.instance()
    if code not in LANGUAGES:
        code = "ru"
    _language = code
    if getattr(app, "_editor_language", None) == code:
        return
    old = getattr(app, "_editor_translator", None)
    if old:
        app.removeTranslator(old)
        old.deleteLater()
    translator = None
    if code == "ru":
        translator = QTranslator(app)
        for folder in (Path(__file__).resolve().parents[1] / "translations",
                       Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))):
            if translator.load("qtbase_ru", str(folder)):
                break
    elif code == "uz":
        translator = UzbekQt(app)
    if translator:
        app.installTranslator(translator)
    app._editor_translator = translator
    app._editor_ru = translator if code == "ru" and not translator.isEmpty() else None
    app._editor_language = code
    QLocale.setDefault(QLocale({"ru": "ru_RU", "en": "en_US", "uz": "uz_UZ"}[code]))

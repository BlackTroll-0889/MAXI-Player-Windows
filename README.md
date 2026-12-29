# ⚡ MAXI Player — Black Troll AI Edition

![MAXI Player Collage](preview_collage.png)


**Версія:** `v1.0 Release`  
**Дата релізу:** `23.12.2026`  
**Редакція та розробка:** **Black Troll AI**

## 🎵 Опис
**MAXI Player** — швидкий, стильний та функціональний нативний аудіоплеєр для всіх популярних дистрибутивів Linux (**Arch Linux**, **Red Hat / Fedora / Rocky / AlmaLinux**, **Debian / Ubuntu / Linux Mint**, **openSUSE**).

### Основні можливості:
* **Професійний звук (DSP):** 10-смуговий еквалайзер, 20 жанрових пресетів, фірмовий режим **💥 БАХ-БАХ (Subwoofer Extreme)**, збереження власних пресетів, регулятори низьких/високих частот, реверберація, баланс, темп та автонормалізація.
* **40+ тем оформлення:** від глибокого чорного OLED до світлих, неонових та студійних скінів.
* **Розумні плейлисти:** вкладки-кнопки в кольорі теми, миттєвий пошук, черга відтворення за номерами (`Q`), підтримка `.m3u8` та `.cue` альбомів, закладки, тексти пісень та запис ефіру (`● REC`).
* **Автономна збірка:** монолітний виконуваний файл `MAXI-Player` для Linux із вшитим рушієм `libmpv` та `PyQt6`.


## 🎨 Галерея тем оформлення (44 скіни)

![Галерея тем MAXI Player](themes_gallery.png)

*Приклади скінів: OLED Pure Black, Cyber Neon, Retro Winamp, Matrix Emerald, Acid Hazard Yellow, Synthwave 84, Snow Minimal Light та Ruby Gold.*

## 🚀 Встановлення та запуск на будь-якому Linux

### Варіант 1: Готовий автономний файл (перевірено на актуальних випусках Ubuntu/Debian, Fedora та Arch)
Завантажте файл `MAXI-Player` зі сторінки [Releases](https://github.com/BlackTroll-0889/MAXI-Player/releases), надайте права на запуск і відкрийте:
```bash
chmod +x MAXI-Player
./MAXI-Player
```

### Варіант 2: Автоматичне встановлення з вихідного коду (Arch, Red Hat/Fedora, Ubuntu/Debian, openSUSE)
```bash
git clone https://github.com/BlackTroll-0889/MAXI-Player.git
cd MAXI-Player
./install.sh
```

#### Встановлення залежностей вручну за дистрибутивом:
* **Arch Linux / Manjaro / EndeavourOS:** `sudo pacman -S python python-pyqt6 mpv ffmpeg`
* **Red Hat / Fedora / Rocky / AlmaLinux:** `sudo dnf install python3 python3-pyqt6 mpv ffmpeg`
* **Debian / Ubuntu / Linux Mint / Pop!_OS:** `sudo apt install python3 python3-pyqt6 mpv ffmpeg`
* **openSUSE:** `sudo zypper install python3 python3-qt6 mpv ffmpeg`

## 🛠️ Технології
* **Інтерфейс та логіка:** Python 3 + PyQt6
* **Звуковий рушій:** Powered by `libmpv` (LGPL/GPL)

## 💛 Підтримка автора (Donations)
**Black Troll AI** працює та розвиває цей проєкт завдяки вашим донатам — це головне джерело його праці та натхнення для нових безкоштовних оновлень.  
Якщо вам сподобався **MAXI Player**, підтримайте розробника донатом або зв'яжіться за реквізитами:
* 📧 **Пошта / Зв'язок:** `bastionsecc@proton.me`
* 💳 **IBAN (Підтримка розробника):** `UA653052990262066400945419489`

---
*© 23.12.2026 Black Troll AI. Всі права захищено.*

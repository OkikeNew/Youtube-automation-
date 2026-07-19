# Okike Content Studio

Okike Content Studio, sosyal medya platformlari (ozellikle Instagram ve YouTube Shorts) icin icerik uretimini, montajini ve yukleme sureclerini otomatize eden kapsamli bir masaustu uygulamasidir. Python ve Tkinter kullanilarak gelistirilmistir.

## Ozellikler

- **Otomatik Indirme:** Instagram Reels ve postlarini Selenium ve Instaloader kullanarak otomatik olarak indirir.
- **Yorum Analizi ve Yakalama:** Bir Instagram gonderisindeki yorumlari tarar, en cok begeni alan yorumlari secer ve otomatik olarak ekran goruntulerini (screenshot) alir.
- **Yapay Zeka Seslendirme (TTS):** Secilen yorumlari edge-tts (Microsoft Neural TTS) kullanarak akici ve gercekci bir sekilde seslendirir. TR ve EN dil destekleri mevcuttur.
- **Otomatik Montaj (Video Duzenleme):** MoviePy kullanarak indirilen videoyu istenen saniyelerde dondurur (freeze), uzerine yorum ekran goruntusunu ekler ve arka plana TTS sesini yerlestirerek nihai videoyu render eder. Istege bagli olarak cerceve tasarimi eklenebilir.
- **YouTube Shorts Entegrasyonu:** Hazirlanan final videosunu Google API v3 kullanarak tek tikla YouTube uzerine (Shorts formati algilama ve etiketleme ozellikleriyle) yukler. Gizlilik ve zamanlama ayarlari yapilabilir.

## Gereksinimler

Projenin calismasi icin bilgisayarinizda asagidakilerin yuklu olmasi gerekir:

- Python 3.8+
- Google Chrome (Selenium icin gereklidir)

Gerekli Python kutuphaneleri (requirements.txt):
```
moviepy
edge-tts
instaloader
selenium
Pillow
google-api-python-client
google-auth-httplib2
google-auth-oauthlib
```

## Kurulum ve Calistirma

1. Projeyi bilgisayariniza indirin:
   ```bash
   git clone <repo-url>
   cd studio
   ```

2. Gerekli bagimliliklari yukleyin:
   ```bash
   pip install moviepy edge-tts instaloader selenium Pillow google-api-python-client google-auth-httplib2 google-auth-oauthlib
   ```

3. Gerekli yetkilendirme dosyalarini hazirlayin:
   - YouTube'a video yuklemek icin Google Cloud Console uzerinden bir proje olusturup YouTube Data API v3'u aktif edin.
   - Olusturdugunuz OAuth 2.0 Client kimlik bilgilerini indirip proje dizinine `tr_client_secrets.json` ve `en_client_secrets.json` olarak yerlestirin. (Bu dosyalar .gitignore'da eklidir ve Guvenlik sebebiyle GitHub'a yuklenmez).

4. Uygulamayi baslatin:
   ```bash
   python main.py
   ```

## Ekran Görüntüleri ve Kullanım

### İndir Sekmesi
![İndir Sekmesi](ss/indir.png)
Instagram video URL'sini girerek videoyu indirebilirsiniz. Ayni sekmeden "SS Cek" diyerek ilgili gonderideki yorumlarin otomatik ekran goruntulerini ve metinlerini yakalayabilirsiniz.

### Montaj Sekmesi
![Montaj Sekmesi](ss/montaj.png)
Indirilen video uzerinde zaman cizelgesi olusturabilir, hangi saniyelerde hangi yorumlarin cikacagini ve okunacagini belirleyebilirsiniz. TTS metinlerini manuel olarak duzenleyebilirsiniz.

### Yukle Sekmesi
![Yukle Sekmesi](ss/yukle.png)
Uretilen final_video.mp4 dosyasina baslik, aciklama, gizlilik ayarlari girerek YouTube'a yukleyebilirsiniz.

### Ayarlar Sekmesi
![Ayarlar Sekmesi](ss/ayarlar.png)
Instagram hesabiniz icin (anonim sinirina takilmamak adina) tarayici uzerinden cookie olusturabilir, YouTube baglantilarinizi yonetebilir ve kanal profil ayarlarini yapabilirsiniz.

## Guvenlik Notu

Proje, kisisel hesaplara yetkisiz erisimi onlemek amaciyla `insta_session.pkl`, `client_secrets.json` gibi cookie ve yetki kimlik dosyalarini `.gitignore` vasitasiyla uzak sunuculara yuklemekten korur. Bu yuzden projeyi baska bir bilgisayara kurdugunuzda veya indirdiginizde, ayarlar kismindan kendi hesaplarinizla yeniden giris yapmaniz gerekmektedir.

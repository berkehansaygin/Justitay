import re
from pathlib import Path


class CleanText:
    def __init__(self, raw_dir, cleaned_dir):
        self.raw_dir = Path(raw_dir)
        self.cleaned_dir = Path(cleaned_dir)
        self.cleaned_dir.mkdir(parents=True, exist_ok=True)

    def clean_text(self, raw_text: str) -> str:
        text = raw_text

        # Satır sonlarını normalize et
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        # Sayfa/footer gürültüleri
        page_noise_patterns = [
            r"(?im)^\s*Yazdır\s*$",
            r"(?im)^\s*PDF Olarak Kaydet\s*$",
            r"(?im)^\s*Önceki Karar\s*$",
            r"(?im)^\s*Sonraki Karar\s*$",
            r"(?im)^\s*Emsal Karar Arama\s*$",
            r"(?im)^\s*Yargıtay İçtihat Merkezi\s*$",
            r"(?im)^\s*Yargıtay Bilgi İşlem Müdürlüğü\s*$",
            r"(?im)^\s*2022 ©.*$",
            r"(?im)^\s*Ara\s*$",
            r"(?im)^\s*DETAYLI ARAMA YARDIM\s*$",
        ]

        for pattern in page_noise_patterns:
            text = re.sub(pattern, " ", text)

        # Genel üst başlıklar
        text = re.sub(r"(?i)\bT\.?\s*C\.?\b", " ", text)
        text = re.sub(r"(?i)\bYARGITAY\b", " ", text)
        text = re.sub(r"(?i)\"?\s*İçtihat Metni\s*\"?", " ", text)
        text = re.sub(r"(?i)\bİÇTİHAT METNİ\b", " ", text)

        # En baştaki daire/kurul + esas/karar satırları
        text = re.sub(
            r"(?im)^\s*(\d+\.\s*)?(Hukuk|Ceza)\s+Dairesi\s+\d{4}/\d+\s*E\.?\s*,?\s*\d{4}/\d+\s*K\.?.*$",
            " ",
            text,
        )

        text = re.sub(
            r"(?im)^\s*(Hukuk Genel Kurulu|Ceza Genel Kurulu|Büyük Genel Kurul|İçtihadı Birleştirme Büyük Genel Kurulu|İçtihadı Birleştirme Hukuk Genel Kurulu|İçtihadı Birleştirme Ceza Genel Kurulu|Hukuk Daireleri Başkanlar Kurulu|Ceza Daireleri Başkanlar Kurulu)\s+\d{4}/\d+\s*E\.?\s*,?\s*\d{4}/\d+\s*K\.?.*$",
            " ",
            text,
        )

        # Metadata satırları
        text = re.sub(r"(?im)^\s*ESAS\s*(NO)?\s*:.*$", " ", text)
        text = re.sub(r"(?im)^\s*KARAR\s*(NO)?\s*:.*$", " ", text)
        text = re.sub(r"(?im)^\s*KARAR\s*TARİHİ\s*:.*$", " ", text)
        text = re.sub(r"(?im)^\s*MAHKEMESİ\s*:.*$", " ", text)
        text = re.sub(r"(?im)^\s*TARİHİ\s*:.*$", " ", text)
        text = re.sub(r"(?im)^\s*NUMARASI\s*:.*$", " ", text)

        # Roma rakamlı bölüm başlıkları
        section_patterns = [
            r"(?im)^\s*[IVXLC]+\.\s*İNCELEME SÜRECİ\s*:?\s*$",
            r"(?im)^\s*[IVXLC]+\.\s*UYUŞMAZLIK\s*:?\s*$",
            r"(?im)^\s*[IVXLC]+\.\s*GEREKÇE\s*:?\s*$",
            r"(?im)^\s*[IVXLC]+\.\s*SONUÇ\s*:?\s*$",
            r"(?im)^\s*KARŞI OY\s*:?\s*$",
        ]

        for pattern in section_patterns:
            text = re.sub(pattern, " ", text)

        # Ara başlıklar
        noisy_titles = [
            "Alacaklı İstemi",
            "Borçlu Cevabı",
            "Mahkeme Kararı",
            "Özel Daire Bozma Kararı",
            "Direnme Kararı",
            "Direnme Kararının Temyizi",
            "Davacı İsteminin Özeti",
            "Davalı Cevabının Özeti",
            "Davacı İstemi",
            "Davalı Cevabı",
            "Dava",
            "Cevap",
            "İlk Derece Mahkemesi Kararı",
            "Bölge Adliye Mahkemesi Kararı",
            "Temyiz",
        ]

        for title in noisy_titles:
            text = re.sub(rf"(?im)^\s*{re.escape(title)}\s*:?\s*$", " ", text)

        # Dosyadaki belgeler incelendi kalıbı
        text = re.sub(
            r"(?im)^\s*\d+\.\s*.*dosyadaki belgeler incelendikten sonra gereği görüşüldü:?\s*$",
            " ",
            text,
        )

        text = re.sub(
            r"(?im)^\s*.*dosyadaki belgeler incelendikten sonra gereği görüşüldü:?\s*$",
            " ",
            text,
        )

        # Üye / başkan / imza satırları
        text = re.sub(r"(?im)^.*\büye\b.*$", " ", text)
        text = re.sub(r"(?im)^.*\bbaşkan\b.*$", " ", text)
        text = re.sub(r"(?im)^.*\bimza\b.*$", " ", text)

        # Paragraf başı numaraları
        text = re.sub(r"(?m)^\s*\d+\.\s+", "", text)

        # Satır ve boşluk düzenleme
        text = re.sub(r"\n+", "\n", text)
        text = re.sub(r"[ \t]+", " ", text)

        # NLP için tek satıra yakın hale getir
        text = text.replace("\n", " ")

        # Satırdan kaçan başlıkları son kez temizle
        text = re.sub(
            r"\b[IVXLC]+\.\s*(İNCELEME SÜRECİ|UYUŞMAZLIK|GEREKÇE|SONUÇ)\b",
            " ",
            text,
            flags=re.IGNORECASE,
        )

        text = re.sub(r"\bKARŞI OY\b", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"\bMAHKEMESİ\s*:", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"\bESAS\s*NO\s*:", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"\bKARAR\s*NO\s*:", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"\bKARAR\s*TARİHİ\s*:", " ", text, flags=re.IGNORECASE)

        # Noktalama ve fazla boşluk temizliği
        text = re.sub(r"\s+([.,;:!?])", r"\1", text)
        text = re.sub(r"\s{2,}", " ", text)

        return text.strip()

    def clean_file(self, raw_file_path: Path):
        raw_file_path = Path(raw_file_path)

        raw_text = raw_file_path.read_text(encoding="utf-8")
        cleaned_text = self.clean_text(raw_text)

        output_name = raw_file_path.stem.replace("_raw", "_cleaned") + ".txt"
        output_path = self.cleaned_dir / output_name

        output_path.write_text(cleaned_text, encoding="utf-8")

        return output_path

    def clean_all(self):
        txt_files = list(self.raw_dir.glob("*.txt"))

        if not txt_files:
            print(f"Raw klasöründe .txt dosyası bulunamadı: {self.raw_dir}")
            return

        print(f"Raw klasörü: {self.raw_dir}")
        print(f"Cleaned klasörü: {self.cleaned_dir}")
        print(f"Bulunan raw dosya sayısı: {len(txt_files)}")

        for file_path in txt_files:
            output_path = self.clean_file(file_path)
            print(f"Temizlendi: {file_path.name} -> {output_path.name}")


if __name__ == "__main__":
    cleaner = CleanText(
        raw_dir=r"C:\Users\berka\Desktop\python_data\bitirme\raw",
        cleaned_dir=r"C:\Users\berka\Desktop\python_data\bitirme\cleaned"
    )

    cleaner.clean_all()

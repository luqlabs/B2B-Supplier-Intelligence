import pandas as pd
import re

# =============================================================
# 1. KONFIGURASI KATA KUNCI — PURELY MADE B2B SUPPLIER FILTER
# =============================================================

BLACKLIST_GMAPS = [
    'supermarket', 'minimarket', 'swalayan', 'mart', 'roti', 'kelontong',
    '.go.id', '.ac.id', 'eceran', 'ecer', 'hampers', 'gift', 'florist',
    'tutup permanen', 'tutup sementara', 'kue', 'bakery', 'retail', 'sachet',
    'dropship', 'titip jual', 'affiliate', 'impor palsu', 'kw',
    'pre-loved', 'bekas', 'paper flower', 'personal', 'rumahan', 'hobi',
    'toko online', 'reseller', 'ready stock',
    # Anti false positive — bukan vendor B2B
    'tujuan wisata', 'objek wisata', 'cooking school', 'sekolah memasak',
    'kedai kopi', 'coffee house', 'kafe', 'cafe', 'restoran', 'restaurant',
    'rumah makan',
    # Anti produk tidak relevan untuk Purely Made
    'kecap', 'dodol', 'tempe', 'kosmetik', 'sabun', 'biji plastik',
    # Anti ritel/oleh-oleh
    # 'oleh-oleh' dan 'oleh oleh' dihapus — terlalu agresif untuk vendor kurma grosir haji
    'souvenir', 'suvenir',
    # Anti supermarket & ritel besar
    'hypermart', 'transmart', 'indomaret', 'alfamart', 'alfamidi',
    'toserba', 'lottemart', 'giant ekstra', 'farmers market',
    # Anti non-supplier jelas
    'kedutaan', 'pasar tradisional', 'pom bensin', 'spbu',
    # 'cod' dihapus — terlalu ambigu di Vendor Name, tidak relevan di GMaps
]

BLACKLIST_TOKPED = [
    'florist', 'gift', 'hampers', 'pre-loved', 'bekas', 'paper flower',
    'eceran', 'ecer', 'retail', 'sachet', 'dropship', 'titip jual',
    'affiliate', 'impor palsu', 'kw', 'personal', 'rumahan', 'hobi',
    'reseller', 'ready stock',
    # Anti false positive
    'tujuan wisata', 'cooking school', 'kedai kopi', 'kafe', 'cafe',
    'restoran', 'restaurant', 'rumah makan',
    'kecap', 'dodol', 'tempe', 'kosmetik', 'sabun',
    'oleh-oleh', 'oleh oleh', 'souvenir', 'suvenir',
    # 'toko online' dihapus dari Tokopedia — label scraping, bukan blacklist
    # 'cod' dihapus — terlalu ambigu
]

# Tier A — Direct Supplier Signal (+3)
WHITELIST_TIER_A = [
    'petani', 'peternak', 'lebah', 'koperasi', 'kebun', 'hutan', 'farm'
]

# Tier B — Nama Daerah / Single-Origin Signal (+3)
# 'java' dihapus — ambigu, tidak spesifik untuk supplier Indonesia
WHITELIST_TIER_B = [
    'sumbawa', 'maluku', 'banda', 'ternate', 'korintji', 'kerinci',
    'garut', 'bali', 'flores', 'toraja', 'gayo', 'aceh', 'banyuwangi',
    'sukabumi', 'lembang', 'madura', 'jawa', 'kebumen'
]

# Tier C — B2B & Quality Signal (+2)
WHITELIST_TIER_C = [
    'pt', 'cv', 'grosir', 'distributor', 'supplier', 'pabrik', 'produsen',
    'rempah', 'spices', 'importir', 'agen', 'pengepul', 'trading', 'ekspor',
    'ud', 'bumdes', 'bulk', 'asli', 'organik', 'organic', 'natural',
    'cold pressed', 'cold-pressed', 'single origin', 'single-origin',
    'grade a', 'premium grade', 'madu', 'kakao', 'vanili', 'lada', 'pala',
    'cengkeh', 'aren', 'kelapa', 'kacang', 'mete',
    # Tambahan: sinyal B2B spesifik
    'gudang',
    # Kurma & dry fruits
    'kurma', 'dates', 'sukari', 'medjool', 'ajwa',
    # Nuts & seeds importir
    'almond', 'walnut', 'hazelnut', 'pistachio', 'macadamia',
    'chia', 'flaxseed', 'biji rami', 'pepitas',
    # Healthy food distributor
    'pemasok produk makanan', 'toko makanan sehat', 'healthy food',
    'whey protein', 'oats', 'suplemen',
    # Coconut & VCO
    'coconut aminos', 'desiccated coconut', 'coconut sugar',
    # Perkebunan & produksi langsung
    'perkebunan', 'kebun raya',
    # Tambahan
    'garam', 'himalaya', 'bunga lawang', 'star anise',
]

# Urutan status untuk sorting (bukan alfabet/emoji)
STATUS_ORDER = {
    '🟢 TARGET UTAMA (Grade A)': 0,
    '🟡 CEK MANUAL (Netral)'   : 1,
    '🔴 SAMPAH (Abaikan)'      : 2
}

# =============================================================
# MAPPING KATEGORI MATERIAL — untuk kolom Kategori_Material
# =============================================================
# Urutan penting: lebih spesifik di atas, lebih umum di bawah
KATEGORI_MATERIAL = [
    # Honey
    ('Madu',         ['madu', 'lebah', 'hutan', 'sumbawa flores kalimantan mahoni']),
    # Dates
    ('Kurma',        ['kurma', 'dates', 'sukari', 'medjool', 'ajwa', 'mabroom']),
    # Spices
    ('Kayu Manis',   ['kayu manis', 'korintji', 'kerinci', 'cinnamon']),
    ('Pala',         ['pala', 'nutmeg', 'mace', 'bunga pala']),
    ('Cengkeh',      ['cengkeh', 'clove']),
    ('Lada',         ['lada', 'pepper', 'peppercorn']),
    ('Vanili',       ['vanili', 'vanilla']),
    ('Kunyit',       ['kunyit', 'turmeric']),
    ('Rempah Lain',  ['rempah', 'spices', 'bumbu', 'ketumbar', 'coriander',
                      'bawang putih', 'garlic', 'bawang bombai', 'onion',
                      'jahe', 'ginger', 'rosemary', 'parsley', 'herbs',
                      'sereh', 'lemongrass', 'daun jeruk']),
    # Salt
    ('Garam',        ['garam', 'salt']),
    # Sweeteners
    ('Gula Kelapa',  ['gula kelapa', 'coconut sugar']),
    ('Gula Aren',    ['gula aren', 'palm sugar', 'aren']),
    ('Stevia',       ['stevia']),
    # Nuts
    ('Kacang Mete',  ['mete', 'cashew']),
    ('Kacang Tanah', ['kacang tanah', 'peanut', 'garut']),
    ('Almond',       ['almond']),
    ('Walnut',       ['walnut']),
    ('Hazelnut',     ['hazelnut']),
    ('Pistachio',    ['pistachio']),
    ('Macadamia',    ['macadamia']),
    # Seeds
    ('Chia & Biji',  ['chia', 'flaxseed', 'biji rami', 'biji labu', 'pumpkin seed',
                      'sunflower seed', 'biji bunga matahari', 'wijen', 'sesame']),
    # Oils
    ('VCO',          ['vco', 'virgin coconut', 'coconut oil']),
    # Grains
    ('Oats',         ['oats', 'oatmeal', 'rolled oat']),
    # Coconut
    ('Kelapa',       ['kelapa', 'coconut', 'desiccated', 'tepung kelapa']),
    # Spreads/Sauces
    ('Coklat/Kakao', ['kakao', 'cocoa', 'coklat', 'chocolate']),
    ('Coconut Aminos', ['coconut aminos', 'kecap kelapa']),
    # Tea & Beverages
    ('Bunga Telang', ['telang', 'butterfly pea']),
    ('Kopi',         ['kopi', 'coffee', 'toraja', 'gayo']),
    ('Teh & Jamu',   ['teh', 'tea', 'jamu', 'rosella', 'jahe merah']),
    # Strawberry
    ('Strawberry',   ['strawberry', 'stroberi', 'lembang']),
    # Packaging
    ('Packaging',    ['packaging', 'botol', 'pouch', 'stiker', 'label',
                      'kotak', 'box', 'jar', 'glass', 'plastik kemasan']),
    # Flour
    ('Tepung',       ['tepung', 'flour', 'cassava', 'singkong']),
]

def deteksi_kategori(vendor_name: str, notes: str) -> str:
    """Deteksi kategori material dari nama vendor dan notes."""
    teks = (vendor_name + ' ' + notes).lower()
    for kategori, keywords in KATEGORI_MATERIAL:
        for kw in keywords:
            if re.search(r'\b' + re.escape(kw) + r'\b', teks, re.IGNORECASE):
                return kategori
    return 'Lainnya'


# =============================================================
# 2. FUNGSI PENCOCOKAN — WORD BOUNDARY REGEX
# =============================================================

def _build_pattern(kata: str) -> str:
    """
    Kata alfabet murni (termasuk spasi) → pakai \\b word boundary.
    Kata dengan karakter khusus (.go.id, cold-pressed, dll) → re.escape saja.
    """
    escaped = re.escape(kata)
    if re.match(r'^[a-zA-Z\s]+$', kata):
        return r'\b' + escaped + r'\b'
    return escaped


def cek_kata(teks: str, daftar_kata: list) -> list:
    """Kembalikan list kata yang cocok dari daftar_kata di dalam teks."""
    cocok = []
    for kata in daftar_kata:
        pattern = _build_pattern(kata)
        if re.search(pattern, teks, re.IGNORECASE):
            cocok.append(kata)
    return cocok


# =============================================================
# 3. FUNGSI KLASIFIKASI UTAMA
# =============================================================

def klasifikasi(row: pd.Series, blacklist: list, is_gmaps: bool = False) -> tuple:
    """
    Proses satu baris, kembalikan:
        (Status_Sortir: str, Alasan_Sortir: str, Skor: int)
    """
    nama    = str(row.get('Vendor Name', '')).strip()
    catatan = str(row.get('Notes', '')).strip()

    # Bersihkan label scraper Tokopedia dari Notes sebelum klasifikasi
    # Contoh: "[Tokopedia] Reseller/Toko Online" → dihapus
    catatan = re.sub(r'\[Tokopedia\][^|.\n]*', '', catatan).strip()

    nama_lower    = nama.lower()
    catatan_lower = catatan.lower()

    # ── BLACKLIST ──────────────────────────────────────────────
    bl_nama    = cek_kata(nama_lower, blacklist)
    bl_catatan = cek_kata(catatan_lower, blacklist)

    if bl_nama or bl_catatan:
        bagian = []
        if bl_nama:    bagian.append(f"Vendor Name mengandung: {bl_nama}")
        if bl_catatan: bagian.append(f"Notes mengandung: {bl_catatan}")
        skor = -2 * (len(bl_nama) + len(bl_catatan))
        return "🔴 SAMPAH (Abaikan)", " | ".join(bagian), skor

    # ── WHITELIST — cek semua tier ─────────────────────────────
    tiers = [
        (WHITELIST_TIER_A, 3),
        (WHITELIST_TIER_B, 3),
        (WHITELIST_TIER_C, 2),
    ]

    skor       = 0
    alasan_bag = []
    ada_tier_a = False
    ada_tier_b = False

    for tier_list, bobot in tiers:
        wl_nama    = cek_kata(nama_lower, tier_list)
        wl_catatan = cek_kata(catatan_lower, tier_list)

        if wl_nama or wl_catatan:
            skor += bobot * (len(wl_nama) + len(wl_catatan))
            if wl_nama:    alasan_bag.append(f"Vendor Name mengandung: {wl_nama}")
            if wl_catatan: alasan_bag.append(f"Notes mengandung: {wl_catatan}")

        if tier_list is WHITELIST_TIER_A and (wl_nama or wl_catatan):
            ada_tier_a = True
        if tier_list is WHITELIST_TIER_B and (wl_nama or wl_catatan):
            ada_tier_b = True

    # Bonus: kombinasi Tier A + Tier B (direct farmer single-origin)
    if ada_tier_a and ada_tier_b:
        skor += 1
        alasan_bag.append("Bonus: kombinasi direct supplier + nama daerah")

    # Bonus: rating GMaps >= 4.5
    if is_gmaps:
        try:
            rating = float(row.get('Rating (1-5)', 0) or 0)
            if rating >= 4.5:
                skor += 1
                alasan_bag.append(f"Bonus: Rating {rating} >= 4.5")
        except (ValueError, TypeError):
            pass

    alasan = " | ".join(alasan_bag) if alasan_bag else "Tidak ada kata kunci yang cocok"

    # ── ATURAN: Tier B saja tidak cukup untuk 🟢 ──────────────
    # Vendor yang hanya punya nama daerah tanpa sinyal B2B lain
    # (misal: "Pulau Flores", "Maluku", "Bali") → turun ke 🟡
    # Cek apakah ada kontribusi Tier C
    wl_c_nama    = cek_kata(nama_lower, WHITELIST_TIER_C)
    wl_c_catatan = cek_kata(catatan_lower, WHITELIST_TIER_C)
    ada_tier_c   = bool(wl_c_nama or wl_c_catatan)

    if ada_tier_b and not ada_tier_a and not ada_tier_c:
        return "🟡 CEK MANUAL (Netral)", alasan + " | [Hanya nama daerah, perlu verifikasi]", skor

    if skor > 0:
        # ── ATURAN: Tidak ada nomor telepon → turun ke 🟡 ────────
        # Khusus Tokopedia: skip cek nomor — platform tidak tampilkan nomor publik
        notes_raw = str(row.get('Notes', '')).lower()
        is_tokopedia = '[tokopedia]' in notes_raw
        if not is_tokopedia:
            phone = str(row.get('WhatsApp/Phone', '')).strip().lower()
            if not phone or phone in ('nan', '-', 'tidak ada', 'n/a', ''):
                return "🟡 CEK MANUAL (Netral)", alasan + " | [Tidak ada nomor telepon]", skor
        return "🟢 TARGET UTAMA (Grade A)", alasan, skor

    return "🟡 CEK MANUAL (Netral)", alasan, skor


# =============================================================
# 4. HELPER: BACA SHEET DENGAN AMAN
# =============================================================

def baca_sheet(filepath: str, sheet_name: str) -> pd.DataFrame:
    """
    header=1 → baris ke-2 sebagai header (baris ke-1 adalah judul gabungan).
    Patch keamanan: strip kolom, fillna pada teks.
    """
    df = pd.read_excel(filepath, sheet_name=sheet_name, header=1)
    df.columns = df.columns.str.strip()
    df['Vendor Name'] = df['Vendor Name'].fillna('')
    df['Notes']       = df['Notes'].fillna('')
    return df


# =============================================================
# 5. HELPER: DEDUPLIKASI
# =============================================================

def deduplikasi(df: pd.DataFrame) -> tuple:
    """
    Deduplikasi berdasarkan Vendor Name + Location (case-insensitive, stripped).
    Kembalikan (df_unik, df_duplikat).
    """
    loc_col = 'Location' if 'Location' in df.columns else None

    key_nama = df['Vendor Name'].str.strip().str.lower()
    key_loc  = (
        df[loc_col].fillna('').str.strip().str.lower()
        if loc_col else pd.Series([''] * len(df), index=df.index)
    )
    df = df.copy()
    df['_dedup_key'] = key_nama + '||' + key_loc

    mask_duplikat = df.duplicated(subset='_dedup_key', keep='first')
    df_duplikat   = df[mask_duplikat].drop(columns=['_dedup_key'])
    df_unik       = df[~mask_duplikat].drop(columns=['_dedup_key'])

    return df_unik, df_duplikat


# =============================================================
# 6. HELPER: EXPORT KE XLSX (2 SHEET)
# =============================================================

def export_xlsx(df_hasil: pd.DataFrame, df_duplikat: pd.DataFrame, output_path: str) -> None:
    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        df_hasil.to_excel(writer, sheet_name='Hasil', index=False)
        df_duplikat.to_excel(writer, sheet_name='Duplikat', index=False)


# =============================================================
# 7. HELPER: PROSES SATU DATASET
# =============================================================

def proses_dataset(
    source_file : str,
    sheet_name  : str,
    blacklist   : list,
    output_file : str,
    is_gmaps    : bool = False,
    label       : str  = ''
) -> None:
    print(f"\n{'=' * 60}")
    print(f"  MEMPROSES: {label}")
    print(f"{'=' * 60}")

    try:
        df = baca_sheet(source_file, sheet_name)
        print(f"  ✔ Berhasil membaca {len(df)} baris dari sheet '{sheet_name}'")

        # Klasifikasi
        hasil = df.apply(
            lambda row: klasifikasi(row, blacklist, is_gmaps=is_gmaps), axis=1
        )
        df['Status_Sortir']     = hasil.apply(lambda x: x[0])
        df['Alasan_Sortir']     = hasil.apply(lambda x: x[1])
        df['Skor']              = hasil.apply(lambda x: x[2])
        df['Kategori_Material'] = df.apply(
            lambda row: deteksi_kategori(
                str(row.get('Vendor Name', '')),
                str(row.get('Notes', ''))
            ), axis=1
        )

        # Deduplikasi
        df_unik, df_duplikat = deduplikasi(df)

        # ── SORTING: pakai STATUS_ORDER, bukan sort alfabet emoji ──
        df_unik['_sort_key'] = df_unik['Status_Sortir'].map(STATUS_ORDER)
        df_unik = df_unik.sort_values(
            by=['_sort_key', '#'],
            ascending=[True, True]
        ).drop(columns=['_sort_key']).reset_index(drop=True)

        # Export
        export_xlsx(df_unik, df_duplikat, output_file)

        # Ringkasan
        print(f"\n  📊 Distribusi Klasifikasi:")
        for status in STATUS_ORDER:
            count = (df_unik['Status_Sortir'] == status).sum()
            print(f"     {status}: {count} vendor")

        # Ringkasan kategori
        print(f"\n  📦 Distribusi Kategori (🟢 saja):")
        green_df = df_unik[df_unik['Status_Sortir'] == '🟢 TARGET UTAMA (Grade A)']
        kat_counts = green_df['Kategori_Material'].value_counts()
        for kat, cnt in kat_counts.items():
            print(f"     {kat}: {cnt} vendor")

        print(f"\n  📁 Output  : {output_file}")
        print(f"     Sheet 'Hasil'    → {len(df_unik)} baris unik")
        print(f"     Sheet 'Duplikat' → {len(df_duplikat)} baris duplikat")

        # Top 5 target
        top5 = df_unik[df_unik['Status_Sortir'] == '🟢 TARGET UTAMA (Grade A)'].head(5)
        if not top5.empty:
            print(f"\n  🏆 Top 5 Target Utama (Skor Tertinggi):")
            for _, r in top5.iterrows():
                print(f"     [{r['Skor']:+d}] {str(r['Vendor Name'])[:55]}")

    except Exception as e:
        print(f"\n  ❌ ERROR: {e}")
        import traceback
        traceback.print_exc()


# =============================================================
# 8. MAIN
# =============================================================

SOURCE = 'Raw Data Hasil Scraping.xlsx'

proses_dataset(
    source_file = SOURCE,
    sheet_name  = 'Vendor Database',
    blacklist   = BLACKLIST_GMAPS,
    output_file = 'GMaps_Tersortir.xlsx',
    is_gmaps    = True,
    label       = 'Vendor Database — Google Maps'
)

proses_dataset(
    source_file = SOURCE,
    sheet_name  = 'Tokopedia Database',
    blacklist   = BLACKLIST_TOKPED,
    output_file = 'Tokopedia_Tersortir.xlsx',
    is_gmaps    = False,
    label       = 'Tokopedia Database'
)

print(f"\n{'=' * 60}")
print("  ✅ SEMUA PROSES SELESAI — PURELY MADE SUPPLIER FILTER")
print(f"{'=' * 60}")
print("  GMaps_Tersortir.xlsx     → sheet: Hasil | Duplikat")
print("  Tokopedia_Tersortir.xlsx → sheet: Hasil | Duplikat")
print(f"{'=' * 60}\n")
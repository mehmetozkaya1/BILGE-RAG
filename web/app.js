const KONULAR = [
  { baslik: "İzin ve devam", sorular: [
    "Yıllık izin süresi kaç gündür?",
    "Annem hastanede yatıyor, ona bakmak için izin alabilir miyim?",
    "Haftada kaç gün evden çalışabilirim?",
  ] },
  { baslik: "Görevlendirme ve yolluk", sorular: [
    "Görevden döndüm, yolluğumu nasıl alırım?",
    "Şehir dışı bir görev için araç nasıl alırım?",
  ] },
  { baslik: "Bilişim ve güvenlik", sorular: [
    "USB bellek kullanabilir miyim?",
    "Kurum dizüstü bilgisayarım çalındı, ne yapmalıyım?",
  ] },
  { baslik: "Evrak ve başvurular", sorular: [
    "Bilgi edinme başvurusuna kaç gün içinde cevap verilir?",
    "EBYS'ye eklenebilecek dosya boyutu sınırı nedir?",
  ] },
];
const HARFLER = "abcdefghij";

const form = document.getElementById("form");
const soruKutusu = document.getElementById("soru");
const gonderDugmesi = document.getElementById("gonder");
const yapraklar = document.getElementById("yapraklar");

let seciliYaprak = null;

function el(etiket, sinif, ...icerik) {
  const e = document.createElement(etiket);
  if (sinif) e.className = sinif;
  for (const parca of icerik) e.append(parca);
  return e;
}

function letter(no) {
  return HARFLER[no - 1] ?? String(no);
}

/* Durum ve belge kapsamı */

async function refreshStatus(ilkYukleme = false) {
  const durum = document.getElementById("durum");
  try {
    const veri = await (await fetch("/api/durum")).json();
    durum.dataset.durum = veri.model ? "hazir" : "kapali";
    durum.textContent = veri.model ? "Yerel model hazır" : "Yerel model kapalı: scripts\\start_server.bat dosyasını çalıştırın";
    if (ilkYukleme) renderCoverage(veri.belgeler);
  } catch {
    durum.dataset.durum = "kapali";
    durum.textContent = "Uygulama sunucusuna ulaşılamıyor";
  }
}

function renderCoverage(belgeler) {
  for (const katman of ["mevzuat", "ic"]) {
    const liste = document.getElementById(`liste-${katman}`);
    const secilen = belgeler.filter(b => b.katman === katman);
    document.getElementById(`kapsam-${katman}`).textContent =
      `${katman === "mevzuat" ? "Mevzuat" : "İç belgeler"} (${secilen.length})`;
    for (const b of secilen) {
      const satir = el("li", "", b.kisa_ad);
      satir.append(el("span", "", katman === "ic" ? `${b.belge_adi}, Rev. ${b.revizyon}` : b.belge_adi));
      liste.append(satir);
    }
  }
}

function renderTopics() {
  const kutu = document.getElementById("konular");
  for (const konu of KONULAR) {
    const liste = el("ul");
    for (const soru of konu.sorular) {
      const dugme = el("button", "ornek-soru", soru);
      dugme.type = "button";
      dugme.addEventListener("click", () => { soruKutusu.value = soru; form.requestSubmit(); });
      liste.append(el("li", "", dugme));
    }
    kutu.append(el("div", "konu", el("h3", "", konu.baslik), liste));
  }
}

/* Cevap metni: paragraflar, **kalın** ve [n] atıfları */

function formatAnswer(metin, yaprak) {
  const parca = document.createDocumentFragment();
  // Model cümle ortasında satır kırıyor: tek satır sonlarını boşluğa çevir, liste satırlarını koru
  metin = metin.replace(/(?<!\n)\n(?!\n|\s*(?:[-•*]|[a-zçğıöşü]\)|\d{1,2}[.)])\s)/g, " ");
  for (const paragraf of metin.split(/\n{2,}/)) {
    const p = el("p");
    paragraf.split("\n").forEach((satir, i) => {
      if (i > 0) p.append(el("br"));
      for (const s of satir.split(/(\*\*[^*]+\*\*|\[\d+\])/)) {
        if (/^\*\*[^*]+\*\*$/.test(s)) {
          p.append(el("strong", "", s.slice(2, -2)));
        } else if (/^\[\d+\]$/.test(s)) {
          const no = Number(s.slice(1, -1));
          const ref = el("button", "ilgi-ref", `(${letter(no)})`);
          ref.type = "button";
          ref.title = "Dayanak belgede göster";
          ref.addEventListener("click", e => { e.stopPropagation(); selectSheet(yaprak); focusSource(no); });
          p.append(ref);
        } else if (s) {
          p.append(s);
        }
      }
    });
    parca.append(p);
  }
  return parca;
}

function liveText(ham, rag) {
  if (!rag) return ham.trim() || null;
  const i = ham.indexOf("Cevap:");
  return i < 0 ? null : ham.slice(i + 6).trim() || null;
}

function setWaiting(metinAlani, yazi) {
  metinAlani.replaceChildren(el("p", "bekleme", yazi));
}

/* Güvenilirlik skoru */

function meter(deger, sinif = "olcek") {
  const dolu = el("i");
  dolu.style.width = `${deger}%`;
  const olcek = el("span", sinif, dolu);
  olcek.setAttribute("aria-hidden", "true");
  return olcek;
}

function confidenceText(guven) {
  return guven.puan === null ? guven.etiket : `${guven.etiket}, ${guven.puan}/100`;
}

function renderConfidence(guven) {
  const kutu = document.getElementById("guven");
  kutu.replaceChildren();
  if (!guven || guven.seviye === "belgesiz") return;

  const bolum = el("section", "guven-kutusu", el("h3", "", `Güvenilirlik: ${confidenceText(guven)}`));
  bolum.dataset.seviye = guven.seviye;
  if (guven.olcutler.length) {
    const liste = el("ul", "olcutler");
    for (const o of guven.olcutler) {
      const deger = o.deger === null ? el("span", "olcut-bos", o.bos) : el("span", "olcut-deger", `%${o.deger}`);
      liste.append(el("li", "", el("span", "olcut-ad", o.ad), o.deger === null ? "" : meter(o.deger, "olcek kucuk"), deger));
    }
    bolum.append(liste);
  }
  for (const n of guven.notlar) bolum.append(el("p", "guven-not", n));
  if (guven.puan !== null) {
    bolum.append(el("p", "guven-aciklama",
      "Skor, cevabın atıf verdiği maddeden ne kadar doğrulanabildiğini ölçer: alıntı maddede geçiyor mu, " +
      "sayılar ve ifadeler maddeden mi geliyor, madde soruyla ilgili mi. Yüksek skor doğruluk garantisi değildir; hükmü okuyun."));
  }
  kutu.append(bolum);
}

/* Sağ panel */

function renderSources(yaprak) {
  const { kaynaklar = [], kayit = null, rag } = yaprak?.veri ?? {};
  const aciklama = document.getElementById("dayanak-aciklama");
  const liste = document.getElementById("kaynaklar");
  const alinti = document.getElementById("alinti");
  liste.replaceChildren();
  alinti.replaceChildren();
  renderConfidence(kayit?.guven);

  if (yaprak && !rag) {
    aciklama.textContent = "Bu cevap belgesiz modda üretildi; dayandığı bir kurum belgesi yok.";
    return;
  }
  if (!kaynaklar.length) {
    aciklama.textContent = "Bir soru sorduğunuzda cevabın dayandığı maddeler burada listelenir.";
    return;
  }

  const anilan = new Set((kayit?.kaynaklar ?? []).filter(k => k.atif).map(k => k.no));
  aciklama.textContent = `Bu soru için ${kaynaklar.length} bölüm bulundu. ` + (!kayit
    ? "Cevap hazırlanıyor."
    : anilan.size ? "Cevapta anılanlar işaretli." : "Model cevabında bunların hiçbirine atıf yapmadı.");

  if (kayit?.alinti && kayit.alinti !== "Yok") {
    const metin = kayit.alinti.replace(/\[(\d+)\]/g, (_, n) => `(${letter(Number(n))})`);
    alinti.append(el("div", "alinti-kutusu",
      el("h3", "", "Modelin alıntısı, madde metniyle karşılaştırın"), el("p", "", metin)));
  }

  kaynaklar.forEach((k, i) => {
    const no = i + 1;
    const meta = k.katman === "ic"
      ? `İç belge, Rev. ${k.revizyon}, yürürlük ${k.yururluk}`
      : `Mevzuat, PDF sayfa ${k.sayfa}`;
    const ac = el("details", "", el("summary", "", "Madde metnini göster"), el("div", "madde", k.gosterim));
    const satir = el("li", `kaynak${anilan.has(no) ? " anilan" : ""}`,
      el("span", "harf", letter(no)),
      el("div", "",
        el("div", "kaynak-baslik", `${k.kisa_ad}, ${k.konum}`),
        el("div", "kaynak-alt", k.baslik),
        el("div", "kaynak-meta", meta)),
      ac);
    satir.id = `kaynak-${no}`;
    liste.append(satir);
  });
}

function focusSource(no) {
  const satir = document.getElementById(`kaynak-${no}`);
  if (!satir) return;
  satir.querySelector("details").open = true;
  satir.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  satir.classList.remove("vurgu");
  void satir.offsetWidth;
  satir.classList.add("vurgu");
}

function keepInView(yaprak) {
  const kutu = yapraklar.scrollHeight > yapraklar.clientHeight ? yapraklar : document.scrollingElement;
  if (kutu.scrollHeight - kutu.scrollTop - kutu.clientHeight < 160) yaprak.scrollIntoView({ block: "end" });
}

function selectSheet(yaprak) {
  if (seciliYaprak === yaprak) return;
  seciliYaprak?.classList.remove("secili");
  seciliYaprak = yaprak;
  yaprak.classList.add("secili");
  renderSources(yaprak);
}

/* Yaprak (bir soru-cevap) */

function createSheet(soru, rag) {
  const tarih = new Date().toLocaleString("tr-TR",
    { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
  const ust = el("dl", "ust-bilgi",
    el("dt", "", "Konu"), el("dd", "konu-metni", soru),
    el("dt", "", "Tarih"), el("dd", "", tarih));
  const metinAlani = el("div", "metin");
  const yaprak = el("article", "yaprak", ust);
  if (!rag) yaprak.append(el("p", "uyari", "Belgesiz cevap: kurum belgelerine dayanmıyor, modelin genel bilgisinden üretildi."));
  yaprak.append(metinAlani);
  yaprak.veri = { rag, kaynaklar: [], kayit: null };
  yaprak.addEventListener("click", () => selectSheet(yaprak));
  setWaiting(metinAlani, rag ? "Belgeler taranıyor…" : "Cevap yazılıyor…");
  yapraklar.append(yaprak);
  selectSheet(yaprak);
  yaprak.scrollIntoView({ block: "end" });
  return { yaprak, metinAlani };
}

function finishSheet(yaprak, metinAlani, kayit) {
  yaprak.veri.kayit = kayit;
  metinAlani.replaceChildren(formatAnswer(kayit.cevap, yaprak));

  const guven = el("dd", "guven", confidenceText(kayit.guven));
  guven.dataset.seviye = kayit.guven.seviye;
  if (kayit.guven.puan !== null) guven.prepend(meter(kayit.guven.puan));
  yaprak.querySelector(".ust-bilgi").append(el("dt", "", "Güven"), guven);

  const anilanlar = kayit.kaynaklar.filter(k => k.atif);
  if (anilanlar.length) {
    const ilgi = el("dl", "ilgi", el("dt", "", "İlgi"));
    for (const k of anilanlar) {
      ilgi.append(el("dd", "", el("b", "", `(${letter(k.no)})`), `${k.kisa_ad}, ${k.konum} (${k.baslik})`));
    }
    yaprak.append(ilgi);
  }
  const sure = (s) => s.toLocaleString("tr-TR", { maximumFractionDigits: 1 });
  yaprak.append(el("p", "alt-not", kayit.rag
    ? `Arama ${sure(kayit.sure_arama)} sn, cevap ${sure(kayit.sure_uretim)} sn`
    : `Cevap ${sure(kayit.sure_uretim)} sn`));

  seciliYaprak = null;
  selectSheet(yaprak);
  anilanlar.forEach(k => document.getElementById(`kaynak-${k.no}`)?.classList.add("vurgu"));
}

async function askQuestion(soru, rag) {
  const { yaprak, metinAlani } = createSheet(soru, rag);
  gonderDugmesi.disabled = true;
  try {
    const yanit = await fetch("/api/sor", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ soru, rag }),
    });
    const okuyucu = yanit.body.getReader();
    const cozucu = new TextDecoder();
    let tampon = "";
    while (true) {
      const { value, done } = await okuyucu.read();
      if (done) break;
      tampon += cozucu.decode(value, { stream: true });
      const olaylar = tampon.split("\n\n");
      tampon = olaylar.pop();
      for (const satir of olaylar) {
        if (satir.startsWith("data: ")) handleEvent(JSON.parse(satir.slice(6)), yaprak, metinAlani);
      }
    }
  } catch {
    metinAlani.replaceChildren(el("p", "hata", "Uygulama sunucusuna ulaşılamadı. Sayfayı yenileyip tekrar deneyin."));
  } finally {
    gonderDugmesi.disabled = false;
    soruKutusu.focus();
    refreshStatus();
  }
}

function handleEvent(olay, yaprak, metinAlani) {
  if (olay.tur === "kaynaklar") {
    yaprak.veri.kaynaklar = olay.kaynaklar;
    renderSources(yaprak);
    if (yaprak.veri.rag) setWaiting(metinAlani, "İlgili hüküm seçiliyor…");
  } else if (olay.tur === "parca") {
    const metin = liveText(olay.ham, yaprak.veri.rag);
    if (metin) {
      metinAlani.replaceChildren(formatAnswer(metin, yaprak));
      metinAlani.lastElementChild.classList.add("imlec");
      keepInView(yaprak);
    }
  } else if (olay.tur === "bitti") {
    finishSheet(yaprak, metinAlani, olay.kayit);
    keepInView(yaprak);
  } else if (olay.tur === "hata") {
    metinAlani.replaceChildren(el("p", "hata", olay.mesaj));
  }
}

/* Soru alanı */

form.addEventListener("submit", e => {
  e.preventDefault();
  const soru = soruKutusu.value.trim();
  if (!soru || gonderDugmesi.disabled) return;
  const rag = form.elements.mod.value === "rag";
  soruKutusu.value = "";
  resizeInput();
  askQuestion(soru, rag);
});

soruKutusu.addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); }
});

function resizeInput() {
  soruKutusu.style.height = "auto";
  soruKutusu.style.height = `${soruKutusu.scrollHeight}px`;
}
soruKutusu.addEventListener("input", resizeInput);

renderTopics();
refreshStatus(true);
setInterval(refreshStatus, 20000);

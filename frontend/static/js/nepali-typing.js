// Roman → Nepali typing for fields marked data-nepali-typing.
// When the switch is on, each word typed in English letters becomes Nepali
// (Devanagari) as soon as a space or punctuation mark is typed:
//   "saDakmaa khaalDo" → "सडकमा खाल्डो"
// Capital letters give the retroflex sounds: T ट, Th ठ, D ड, Dh ढ, N ण, Sh ष.
(function () {
  const fields = document.querySelectorAll("[data-nepali-typing]");
  const toggles = document.querySelectorAll("[data-nepali-toggle]");
  if (!fields.length || !toggles.length) return;

  // Longest keys are tried first, so "chh" wins over "ch" and "c".
  const VOWELS = {
    a: ["अ", ""], aa: ["आ", "ा"], A: ["आ", "ा"],
    i: ["इ", "ि"], ii: ["ई", "ी"], ee: ["ई", "ी"], I: ["ई", "ी"],
    u: ["उ", "ु"], uu: ["ऊ", "ू"], oo: ["ऊ", "ू"], U: ["ऊ", "ू"],
    e: ["ए", "े"], ai: ["ऐ", "ै"], o: ["ओ", "ो"], au: ["औ", "ौ"], ou: ["औ", "ौ"],
    R: ["ऋ", "ृ"],
  };
  const CONSONANTS = {
    k: "क", kh: "ख", g: "ग", gh: "घ", ng: "ङ",
    c: "च", ch: "च", chh: "छ", Ch: "छ", j: "ज", jh: "झ", ny: "ञ",
    T: "ट", Th: "ठ", D: "ड", Dh: "ढ", N: "ण",
    t: "त", th: "थ", d: "द", dh: "ध", n: "न",
    p: "प", ph: "फ", f: "फ", b: "ब", bh: "भ", m: "म",
    y: "य", r: "र", l: "ल", w: "व", v: "व",
    sh: "श", Sh: "ष", s: "स", h: "ह",
    x: "क्ष", ksh: "क्ष", tr: "त्र", gy: "ज्ञ", q: "क", z: "ज",
  };
  const SIGNS = { M: "ं", H: "ः", "~": "ँ" };
  const HALANT = "्";
  const keys = (table) => Object.keys(table).sort((a, b) => b.length - a.length);
  const VOWEL_KEYS = keys(VOWELS);
  const CONSONANT_KEYS = keys(CONSONANTS);

  function match(word, i, list) {
    return list.find((key) => word.startsWith(key, i));
  }

  function toNepali(word) {
    if (word[0] === "N" && /^N[a-z]/.test(word)) word = "n" + word.slice(1); // a capital N starting a name ("Naya") means न, not ण
    let out = "";
    let afterConsonant = false;
    for (let i = 0; i < word.length; ) {
      const digit = "0123456789".indexOf(word[i]);
      const vowel = match(word, i, VOWEL_KEYS);
      const consonant = vowel ? null : match(word, i, CONSONANT_KEYS);
      if (vowel) {
        out += afterConsonant ? VOWELS[vowel][1] : VOWELS[vowel][0];
        afterConsonant = false;
        i += vowel.length;
      } else if (consonant) {
        out += (afterConsonant ? HALANT : "") + CONSONANTS[consonant];
        afterConsonant = true;
        i += consonant.length;
      } else if (/[A-Z]/.test(word[i]) && !(SIGNS[word[i]] && out)) {
        // A capital with no special meaning (e.g. "Sadak" at the start of a sentence) counts as lowercase.
        word = word.slice(0, i) + word[i].toLowerCase() + word.slice(i + 1);
      } else {
        out += SIGNS[word[i]] || (digit >= 0 ? "०१२३४५६७८९"[digit] : word[i]);
        afterConsonant = false;
        i += 1;
      }
    }
    return out;
  }

  // Convert the English-letter word just before the cursor.
  function convertLastWord(field, endOffset) {
    const caret = field.selectionStart - endOffset;
    const before = field.value.slice(0, caret);
    const found = before.match(/[A-Za-z~0-9]+$/);
    if (!found) return;
    const nepali = toNepali(found[0]);
    const start = caret - found[0].length;
    field.value = field.value.slice(0, start) + nepali + field.value.slice(caret);
    const newCaret = start + nepali.length + endOffset;
    field.setSelectionRange(newCaret, newCaret);
  }

  const STORAGE_KEY = "nv-nepali-typing";
  let enabled = localStorage.getItem(STORAGE_KEY) === "on";

  function render() {
    toggles.forEach((toggle) => (toggle.checked = enabled));
    fields.forEach((field) => field.setAttribute("lang", enabled ? "ne" : "en"));
  }
  toggles.forEach((toggle) =>
    toggle.addEventListener("change", () => {
      enabled = toggle.checked;
      localStorage.setItem(STORAGE_KEY, enabled ? "on" : "off");
      render();
    })
  );
  render();

  fields.forEach((field) => {
    field.addEventListener("input", (event) => {
      if (!enabled) return;
      const typed = event.inputType === "insertLineBreak" ? "\n" : event.data;
      if (!typed || !/^[\s.,?!;:()"'-]$/.test(typed)) return;
      if (typed === ".") {
        // A full stop becomes the Nepali danda (।).
        const caret = field.selectionStart;
        field.value = field.value.slice(0, caret - 1) + "।" + field.value.slice(caret);
        field.setSelectionRange(caret, caret);
      }
      convertLastWord(field, 1);
    });
    // Convert the last word too when the citizen leaves the field.
    field.addEventListener("blur", () => {
      if (enabled && field.selectionStart === field.value.length) convertLastWord(field, 0);
    });
  });

  window.nepaliTyping = { toNepali }; // handy for checking words in the browser console
})();

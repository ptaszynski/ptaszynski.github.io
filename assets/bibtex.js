/* ============================================================
   BibTeX records for the entries of assets/publications.json

   - publications.htm shows a record on the BibTeX card of an entry.
   - scripts/bibtex_check.js builds and tests all records with Node.

   An entry with a "bibtex" value keeps that record unchanged.
   The other records are built from the fields of the entry. The
   venue text is split at its commas, and only the parts with a
   known form (volume, issue, pages, date, place) become fields.
   The records are UTF-8.
   ============================================================ */

(function (root, factory) {
	if (typeof module === "object" && module.exports) { module.exports = factory(); }
	else { root.PubBibtex = factory(); }
})(typeof self !== "undefined" ? self : this, function () {
	"use strict";

	// Addresses inside the site are written as absolute addresses.
	const SITE = "https://ptaszynski.github.io/";

	const CJK = /[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff\uff66-\uff9f]/;
	const KANA = /[\u3040-\u30ff\uff66-\uff9f]/;

	const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
	const MONTH_WORD = "(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)";
	const MONTH_RE = new RegExp("(?:^|[^A-Za-z])(" + MONTH_WORD + ")(?![A-Za-z])");

	const STOPWORDS = new Set(("a,an,the,of,on,in,for,and,or,but,to,with,from,by,is,are,be,as,at,it,its,so,not,using,based," +
		"study,analysis,approach,model,models,method,methods,toward,towards,how,what,why,when,where,which,who,whom,whose," +
		"can,do,does,should,would,could,may,might,must,shall,will,you,your,we,our,this,that,these,those,there").split(","));

	// Letters that Unicode does not split into a base letter and a mark.
	const PLAIN = { "ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ß": "ss", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "ı": "i" };

	function ascii(s) {
		return String(s || "")
			.replace(/[łŁøØđĐßæÆœŒı]/g, (c) => PLAIN[c])
			.normalize("NFKD").replace(/[\u0300-\u036f]/g, "");
	}

	function slug(s, maxLen) {
		return ascii(s).replace(/[^A-Za-z0-9]+/g, "").slice(0, maxLen || 25);
	}

	function capitalised(word) {
		return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
	}

	// ---- Authors -----------------------------------------------

	// "A, B and C (Editors)" becomes { names: [A, B, C], role: "editors" }.
	// Names are split at the comma, the full-width comma, "and" and "&".
	function splitAuthors(text) {
		let role = "";
		const plain = String(text || "").replace(
			/\s*[(（]\s*(Editors?|Eds?\.?|Advisors?|Supervisors?)\b[^)）]*[)）]/gi,
			(all, word) => { role = /^ed/i.test(word) ? "editors" : "advisors"; return ""; });
		const names = plain
			.split(/\s*[,，、]\s*|\s+(?:and|&)\s+/i)
			.map((n) => n.replace(/^(?:and|&)\s+/i, "").replace(/[:：;；.]+$/, "").trim())
			.filter(Boolean);
		return { names: names, role: role };
	}

	function isCapsWord(word) {
		const letters = word.replace(/[^A-Za-zÀ-ž]/g, "");
		return letters.length >= 2 && letters === letters.toUpperCase();
	}

	// Names that some entries print with the family name first, in Latin
	// letters. Other entries of the list print the same person with the
	// family name last, so the family name is known.
	const FAMILY_FIRST = new Set([
		"ptaszynski michal", "nowakowski karol", "masui fumito", "shi wenhan", "liu zhenzhen",
		"dan shunsuke", "chia zheng lin", "luo wen", "wang lu",
		"kouassi kouakou kan maxime", "gondesi sampath kumar reddy",
		"chang zi shen", "chang zishen", "shum kit may", "ha heon-myeong", "pham xuan quyen",
	]);

	function familyFirst(name) {
		return FAMILY_FIRST.has(ascii(name).toLowerCase().replace(/\s+/g, " ").trim());
	}

	// The form of one name in the author field.
	// - A name in Japanese script stays whole, in braces.
	// - "PTASZYNSKI Michal" and "Michal PTASZYNSKI" mark the family name with
	//   capitals, so the name becomes "Ptaszynski, Michal".
	// - A name of the list FAMILY_FIRST becomes "Family, Given".
	// - Another name printed in capitals only stays as printed, in braces.
	// - Every other name stays as printed. BibTeX reads its last word as the family name.
	function bibName(name) {
		if (CJK.test(name)) return "{" + name + "}";
		const words = name.split(/\s+/);
		const caps = words.filter(isCapsWord);
		if (familyFirst(name)) {
			const w = words.map((x) => (isCapsWord(x) ? x.split("-").map(capitalised).join("-") : x));
			return w[0] + ", " + w.slice(1).join(" ");
		}
		if (caps.length && caps.length === words.length && words.length > 1) return "{" + name + "}";
		if (caps.length && words.length > 1) {
			const family = caps.map((w) => w.split("-").map(capitalised).join("-")).join(" ");
			const given = words.filter((w) => !isCapsWord(w)).join(" ");
			return family + ", " + given;
		}
		return name;
	}

	function bibAuthors(text) {
		return splitAuthors(text).names.map(bibName).join(" and ");
	}

	// ---- Keys --------------------------------------------------

	// Family names in Latin letters for first authors whose name an entry
	// prints in Japanese script. The left side is the name as printed, without
	// spaces. A reading comes from a source that prints the person in Latin
	// letters: the paper, the record of the publisher, the same paper in
	// English in this list, or another entry of this list by the same group
	// of authors. The owner of the site confirmed the readings of 14 further
	// names himself on 2026-12-26: Aruga, Imai, Imazeki, Kudo, Nekomoto, Ota,
	// Saito, Sato, Sekiguchi, Sugawara, Takeo, Tamori, Tsubata and Yoshida
	// (吉田翔稀). A name that is absent here has no confirmed reading yet,
	// and its entry keeps the id as key. Add a line when a new first author
	// appears in Japanese script.
	const KEY_FAMILY = {
		"安彦智史": "Abiko", "阿部貴駿": "Abe", "荒木健治": "Araki", "荒田真輝": "Arata",
		"有賀智貴": "Aruga", "藤本大地": "Fujimoto", "畠山鈴生": "Hatakeyama", "今井涼太": "Imai",
		"今関理人": "Imazeki", "石井直人": "Ishii", "石戸谷公貴": "Ishitoya", "河邉裕也": "Kawabe",
		"近藤大": "Kondo", "工藤玲己": "Kudo", "黒田英慈": "Kuroda", "栗達": "Li",
		"劉真真": "Liu", "前田康成": "Maeda", "桝井文人": "Masui", "中島陽子": "Nakajima",
		"中嶋悠太": "Nakajima", "猫本隆哲": "Nekomoto", "及川佑人": "Oikawa", "太田将太郎": "Ota",
		"斎藤健斗": "Saito", "酒井伴彰": "Sakai", "佐藤兼示": "Sato", "関口育栄": "Sekiguchi",
		"柴田祥伍": "Shibata", "重延宙": "Shigenobu", "菅原葵": "Sugawara", "田所優一": "Tadokoro",
		"高野海里": "Takano", "武尾涼子": "Takeo", "田森湧斗": "Tamori", "寺下俊": "Terashita",
		"津端俊尚": "Tsubata", "谷川原綾子": "Yagahara", "吉田泰裕": "Yoshida", "吉田翔稀": "Yoshida",
		"結城政宗": "Yuki", "張月出": "Zhang",
	};
	// One person can have two readings. The paper of p0316 prints 劉真真 as
	// "Shinshin Ryu", and the later papers print "Zhenzhen Liu". An entry that
	// is listed here has the reading of its own paper.
	const KEY_FAMILY_OF_ENTRY = { p0316: "Ryu" };

	// The family name of the first author in Latin letters, or "" when the
	// entry prints that name in Japanese script and KEY_FAMILY has no reading
	// of it. The name of the owner of the site is known in both scripts.
	function keySurname(p) {
		const first = splitAuthors(p.authors).names[0] || "";
		if (!first) return "";
		if (CJK.test(first)) {
			if (/プタシンスキ/.test(first)) return "Ptaszynski";
			const own = Object.prototype.hasOwnProperty;
			if (own.call(KEY_FAMILY_OF_ENTRY, String(p.id))) return KEY_FAMILY_OF_ENTRY[p.id];
			const plain = first.replace(/[\s\u3000・]/g, "");
			return own.call(KEY_FAMILY, plain) ? KEY_FAMILY[plain] : "";
		}
		const words = first.split(/\s+/);
		const caps = words.filter(isCapsWord);
		let family = words[words.length - 1];
		if (familyFirst(first)) family = words[0];
		else if (caps.length && words.length > 1) family = caps.length === words.length ? words[0] : caps[caps.length - 1];
		return slug(capitalised(family));
	}

	// The first content word of a title, as printed, with a capital first
	// letter: "Emotional", "YACIS", "PolEval". A word of fewer than three
	// letters counts only when it is written in capitals ("AI"). A short or
	// capital first part joins the part after its hyphen ("ML-Ask" gives
	// "MLAsk", and "POST-AL" gives "POSTAL"). A word of two or three capital
	// letters is an abbreviation and no stop word ("IT Security" gives "IT",
	// "WHO Guidelines" gives "WHO"). This does not hold for the words of
	// NEVER_KEY ("How NOT to ..."), and not for a title in which half of the
	// words or more are printed in capitals.
	const NEVER_KEY = new Set("a,an,the,and,or,not,no,of,for,to,on,in,by,at,we,do".split(","));
	function keyWord(text) {
		const plain = ascii(text);
		const words = plain.match(/[A-Za-z]+(?:['’-][A-Za-z]+)*/g) || [];
		const capitals = words.filter((w) => w.length >= 2 && w === w.toUpperCase()).length;
		const mixed = capitals * 2 < words.length;
		for (const w of words) {
			const parts = w.split("-").map((x) => x.replace(/[^A-Za-z]/g, "")).filter(Boolean);
			if (!parts.length) continue;
			const head = parts[0];
			const capsHead = head.length >= 2 && head === head.toUpperCase();
			let word = parts.length > 1 && (head.length < 3 || capsHead) ? parts.join("") : head;
			const abbreviation = mixed && word.length >= 2 && word.length <= 3 && word === word.toUpperCase() &&
				!NEVER_KEY.has(word.toLowerCase());
			if (!abbreviation && STOPWORDS.has(word.toLowerCase())) continue;
			if (word.length < 3 && !(word.length === 2 && word === word.toUpperCase())) continue;
			return word.charAt(0).toUpperCase() + word.slice(1);
		}
		return "";
	}

	// Family name + year + first content word of the title. A title without a
	// word in Latin letters takes the word from the parallel title, and
	// without a parallel title the id of the entry stands in its place.
	// Without a family name in Latin letters, the key is the id of the entry.
	function baseKey(p) {
		const family = keySurname(p);
		if (!family) return String(p.id || "");
		const word = keyWord(p.title) || keyWord(p.title_alt) || String(p.id || "");
		return family + (p.year || "") + word;
	}

	function explicitKey(record) {
		const m = /^\s*@\w+\s*\{\s*([^,\s]+)\s*,/.exec(String(record || ""));
		return m ? m[1] : "";
	}

	// One key for every entry. Entries with the same key are told apart by
	// "-2", "-3" in the order of their ids, so the key of an older entry
	// stays the same when a new entry is added.
	function keys(pubs) {
		const out = {};
		const taken = new Set();
		pubs.forEach((p) => {
			if (p.bibtex) { out[p.id] = explicitKey(p.bibtex); taken.add(out[p.id]); }
		});
		const rest = pubs.filter((p) => !p.bibtex).slice().sort((a, b) => String(a.id).localeCompare(String(b.id)));
		rest.forEach((p) => {
			const base = baseKey(p);
			let key = base;
			for (let n = 2; taken.has(key); n++) key = base + "-" + n;
			taken.add(key);
			out[p.id] = key;
		});
		return out;
	}

	// ---- Text fields -------------------------------------------

	function texEscape(v) {
		return String(v)
			.replace(/\\/g, "\\textbackslash ")
			.replace(/[{}]/g, (c) => "\\" + c)
			.replace(/[%#&$_]/g, (c) => "\\" + c)
			.replace(/~/g, "\\textasciitilde{}")
			.replace(/\^/g, "\\textasciicircum{}");
	}

	// A word of a title needs braces when a style may change its capitals:
	// "ML-Ask", "BERT", "qWALS", "N-gram".
	function needsBraces(word) {
		return word.split("-").some((part, i, parts) => {
			const letters = part.replace(/[^A-Za-zÀ-ž]/g, "");
			if (!letters) return false;
			if (/\p{Lu}/u.test(letters.slice(1))) return true;
			return parts.length > 1 && letters.length === 1 && letters === letters.toUpperCase() && /[a-z]/.test(word);
		});
	}

	// A title is in sentence case when at least half of its longer words begin
	// with a small letter. In such a title, a later word with a capital is a name.
	// The longer words are the words of four or more letters after the first
	// word, and a text with fewer than three of them is not judged.
	function longWords(words) {
		return words.slice(1).filter((w) => /^[A-Za-zÀ-ž]\p{Ll}{3,}/u.test(w));
	}
	const smallStart = (w) => /^\p{Ll}/u.test(w);
	function isSentenceCase(words) {
		const long = longWords(words);
		if (long.length < 3) return false;
		return long.filter(smallStart).length / long.length >= 0.5;
	}

	// A title and its subtitle can differ in case ("Automatic Cyberbullying
	// Detection: What we know after 10 years of research?"), so each part
	// between colons and dashes is judged by itself. A part with fewer than
	// three longer words takes the result of the whole title, unless all of
	// its longer words begin with a capital. The result is one value per word.
	function sentenceCaseParts(words) {
		const whole = isSentenceCase(words);
		const flags = words.map(() => whole);
		let start = 0;
		const close = (end) => {
			const long = longWords(words.slice(start, end));
			let value = whole;
			if (long.length >= 3) value = long.filter(smallStart).length / long.length >= 0.5;
			else if (!long.some(smallStart)) value = false;
			for (let i = start; i < end; i++) flags[i] = value;
			start = end;
		};
		words.forEach((w, i) => {
			if (/^[–—―-]+$/.test(w)) { close(i); start = i + 1; }
			else if (/:["”’)]*$/.test(w)) close(i + 1);
		});
		close(words.length);
		return flags;
	}

	// Names that keep their capital in every title: languages, peoples,
	// places and services. A word with a hyphen counts when one of its parts
	// is in the list ("Japanese-Chinese", "non-Japanese").
	const PROPER = new Set(("ainu,ajnów,android,arabic,arata,osada,bangla,bengali,buddhist,chinese,chittagonian,cockney," +
		"dar,salaam,english,hokkaido,internet,japan,japanese,japanology,kansai,kitami,korean,markov,okhotsk,okinawa," +
		"pepper,poland,polish,reddit,ryukyuan,sapporo,tabelog,tokyo,twitter,vietnamese,web,wikipedia,youtube,facebook," +
		"google,europe,european,asia,asian,africa,african,american,british,german,french,spanish,russian,thai," +
		"indonesian,malay,hindi,urdu,tamil,turkish,ukrainian,czech,numbears").split(","));
	// A name of two words whose second word is no name by itself: "Big Five",
	// "the Net". Inside a title, both words of "Big Five" keep their capital.
	const PROPER_AFTER = { five: "big", net: "the" };
	const PROPER_BEFORE = { big: "five" };

	function isProper(word) {
		return word.split("-").some((part) =>
			/^\p{Lu}/u.test(part) && PROPER.has(part.replace(/['’]s?$/, "").toLowerCase()));
	}

	// A token with Japanese script: every run of Latin letters with a capital
	// keeps its form ("ChatGPT", "SNS", "Twitter").
	function protectLatinRuns(text) {
		return text.split(/([A-Za-z][A-Za-z0-9\-]*)/).map((piece, i) =>
			(i % 2 && /[A-Z]/.test(piece) ? "{" + texEscape(piece) + "}" : texEscape(piece))).join("");
	}

	// Braces keep the capitals of a word when a style lowers the capitals of
	// titles. They stand around: a word with a capital after its first letter,
	// a name of the list PROPER, a later capital word of a title in sentence
	// case, a capital word after "?", "!", "." or a dash (a style keeps the
	// capital only after a colon, and only when the word follows it directly:
	// a quotation mark before the word takes that place), a capital word
	// before a version number that ends with ".0" ("Society 5.0", and no
	// stop word such as "Over 3.0"), and the Latin words of a title that
	// contains Japanese script. Two names joined by a slash have braces each
	// ("{IEEE}/{UL}").
	function bibTitle(title) {
		const whole = String(title || "");
		const words = whole.split(/\s+/);
		const sentence = sentenceCaseParts(words);
		// A title that is mostly in Japanese script.
		const japanese = (whole.match(/[\u3040-\u30ff\u4e00-\u9fff]/g) || []).length > (whole.match(/[A-Za-z]/g) || []).length;
		let afterBreak = true;    // the first word, and a word after ":", "?", "!", "." or a dash
		let afterStop = false;    // a word after "?", "!", "." or a dash
		let before = "";          // the word before, in small letters
		const braced = (core) => {
			const parts = core.split("/");
			if (parts.length > 1 && parts.every((x) => needsBraces(x) || isProper(x))) {
				return parts.map((x) => "{" + texEscape(x) + "}").join("/");
			}
			return "{" + texEscape(core) + "}";
		};
		const one = (raw, next, sentenceHere) => {
			const m = /^([^A-Za-zÀ-ž0-9]*)(.*?)([^A-Za-zÀ-ž0-9]*)$/.exec(raw);
			const core = m[2];
			let out;
			if ((japanese || CJK.test(raw)) && /[A-Z]/.test(raw)) {
				out = protectLatinRuns(raw);
			} else {
				const capital = /^\p{Lu}/u.test(core);
				const quoted = afterBreak && /["“”‘'«„‚’＂《〈「『]$/.test(m[1]);
				const versioned = /^\d+\.0[:;,.)]*$/.test(next || "") && !STOPWORDS.has(core.toLowerCase());
				const second = PROPER_AFTER[core.toLowerCase()] === before;
				const first = !afterBreak &&
					PROPER_BEFORE[core.toLowerCase()] === String(next || "").replace(/[^A-Za-z]/g, "").toLowerCase();
				const protect = core && !CJK.test(core) && (needsBraces(core) || isProper(core) ||
					(sentenceHere && !afterBreak && /^\p{Lu}\p{Ll}/u.test(core)) ||
					(capital && (afterStop || quoted || versioned || second || first)));
				out = texEscape(m[1]) + (protect ? braced(core) : texEscape(core)) + texEscape(m[3]);
			}
			if (core) before = core.toLowerCase();
			const dash = /^[–—―-]+$/.test(raw);
			if (core || dash) {
				afterStop = /[?!.]["”’)]*$/.test(raw) || dash;
				afterBreak = afterStop || /:["”’)]*$/.test(raw);
			} else if (/:$/.test(raw)) {
				afterBreak = true;    // "（博士論文紹介）:" has no Latin letter and ends with a plain colon
			}
			return out;
		};
		// "TIPPSS—Trust": a dash inside a token divides two words.
		return words.map((raw, i) => (/[^–—―][–—―][^–—―]/.test(raw)
			? raw.split(/([–—―])/).map((piece) => (piece ? one(piece, "", sentence[i]) : "")).join("")
			: one(raw, words[i + 1], sentence[i]))).join(" ");
	}

	// ---- Venue -------------------------------------------------

	function cleanVenue(venue) {
		return String(venue || "")
			.replace(/\s*[(（]\s*Impact factor[^)）]*[)）]/gi, "")
			.replace(/\s*\bdoi:\s*\S+/gi, "")
			.replace(/\s*\(to appear\)/gi, "")
			.replace(/,?\s*pp?\.\s*\?+\s*-\s*\?+/g, "")
			.replace(/((?:19|20)\d{2})\s+at\s+(?=[A-Z])/g, "$1, ")
			.replace(/\s+/g, " ")
			.replace(/[\s,.;．，]+$/, "")
			.trim();
	}

	// Split at commas outside brackets and quotation marks, and at a full
	// stop that ends a part ("pp. 71-81. Singapore").
	function splitVenue(text) {
		const marked = text
			.replace(/([\d)）])\.\s+(?=pp?\.|[A-Z\u3040-\u9fff])/g, "$1\u0001 ")
			.replace(/([A-Za-z])\.\s+(?=\()/g, "$1\u0001 ");
		const parts = [];
		let depth = 0, quote = false, cur = "";
		for (let i = 0; i < marked.length; i++) {
			const c = marked[i];
			if (c === "(" || c === "（") depth++;
			else if ((c === ")" || c === "）") && depth) depth--;
			else if (c === "\"" || c === "“" || c === "”") quote = c === "“" ? true : c === "”" ? false : !quote;
			const comma = (c === "," && /\s/.test(marked[i + 1] || " ")) || c === "，" || c === "、" || c === "\u0001";
			if (comma && !depth && !quote) { parts.push(cur); cur = ""; }
			else cur += c;
		}
		parts.push(cur);
		return parts.map((s) => s.trim()).filter(Boolean);
	}

	const MARKER = new RegExp("^(?:" + [
		"(?:Vol(?:ume)?\\.?|v\\.)\\s*[A-Z]?\\d",
		"(?:No\\.?|Number|Issue|Iss\\.?)[.:]?\\s*(?:\\d|\\(?" + MONTH_WORD + ")",
		"pp?\\.?\\s*[\\d?]",
		"Pages?\\b",
		"\\d+\\s+pages\\b",
		"paper\\s*ID", "article\\s*ID", "ID\\.", "Paper\\s+No\\.", "Article\\s+\\d",
		"ISBN", "ISSN",
		"publ\\b", "Published\\b",
		"(?:Special|Thematic)\\s+Issue\\b", "Editorial\\s+to\\b",
		"(?:LNCS|LNAI)\\s+\\d",
		"\\d+\\(\\d+\\)$",
		"Part\\s+[A-H]$",              // "Issue 2, Part A"
		"[A-Z]\\d+-\\d+$",            // the code of a session: "A3-1"
	].join("|") + ")", "i");

	function isDate(part) {
		if (MONTH_RE.test(part) && /\d/.test(part)) return true;
		if (new RegExp("^" + MONTH_WORD + "\\.?$").test(part)) return true;
		if (/(?:19|20)\d{2}\s*[./年]\s*\d{1,2}/.test(part)) return true;
		if (/\d{1,2}\.\d{2}\.(?:19|20)\d{2}/.test(part)) return true;
		if (/^\d{1,2}(?:st|nd|rd|th)?\s*[-–~〜]\s*\d{1,2}(?:st|nd|rd|th)?$/.test(part)) return true;
		return /^[(（]?(?:19|20)\d{2}[)）]?$/.test(part);
	}

	function isMarker(part) { return MARKER.test(part) || isDate(part); }

	// Words that are no part of the name of a place: words for an event and
	// its parts, for a hall or a host, for the form of the event, and others.
	const EVENT_WORD = "Conferences?|Workshops?|Symposi(?:um|a)|Colloquium|Forum|Sessions?|Seminars?|Meetings?|Consortium|" +
		"Tutorials?|Papers?|Abstracts?|Program(?:me)?|Proceedings|Findings|Companion|Volume|Competition|Challenge|Demonstrations?";
	const HALL_WORD = "University|Institute|College|Cent(?:er|re)|Hall|Auditorium|Hotel|Building|Campus";
	const FORM_WORD = "Online|Virtual|Hybrid|Onsite|On-site|On-line|Offline|In-person|Zoom|Remote";
	const OTHER_WORD = "Press|Springer|Elsevier|Publishing|Society|Association|Company|Enterprises|Verlag|Cham|Technology|" +
		"Reports?|Series|held|and|at|in|of|the";
	const NOT_A_PLACE = new RegExp("\\b(?:" + [EVENT_WORD, HALL_WORD, FORM_WORD, OTHER_WORD].join("|") + ")\\b", "i");
	// Words that end the name of a track or of a part of an event ("Main
	// Track", "Student Research", "Posters", "Part II"). Inside the name of a
	// place they are allowed ("Research Triangle Park").
	const TRACK_END = /\b(?:Tracks?|Research|Students?|Posters?|Demos?)$|\bPart(?:\s+[A-Z0-9]+)?$/i;
	const JAPANESE_HALL = "大学|学院|学校|高専|研究所|学会|会館|科学館|図書館|博物館|美術館|公民館|体育館|記念館|講堂|会場|会議場|公会堂";
	const JAPANESE_HALL_END = new RegExp("(?:" + JAPANESE_HALL + ")$");

	function isPlace(part) {
		if (CJK.test(part)) {
			return !KANA.test(part) && !/[\s\dA-Za-z&/／]/.test(part) && part.length <= 8 && !JAPANESE_HALL_END.test(part);
		}
		if (/[\d&/+:;()"“”]/.test(part) || NOT_A_PLACE.test(part) || TRACK_END.test(part)) return false;
		const words = part.split(/\s+/);
		return words.length <= 3 && words.every((w) => /^\p{Lu}[\p{L}'’.\-]*$/u.test(w));
	}

	// For the check of a record: a part of an address that names a hall, a
	// host, a part of an event or the form of an event is no place.
	const NOT_AN_ADDRESS = new RegExp("\\b(?:" + [EVENT_WORD, HALL_WORD, FORM_WORD].join("|") + ")\\b|" +
		"オンライン|ホール|センター|キャンパス|" + JAPANESE_HALL + "|\\d", "i");
	function notAnAddress(part) {
		const text = String(part || "").trim();
		return NOT_AN_ADDRESS.test(text) || TRACK_END.test(text);
	}

	const NOT_IN_PERSON = /^(?:online|virtual|hybrid\b.*|live and on-demand)$|オンライン/i;

	// An event that was held only online has no place. A hybrid event keeps
	// the place that the venue prints: "Poznan, Poland and ONLINE",
	// "沖縄 & ONLINE", "Gdańsk / Online", "調布市及びオンライン", "ONLINE / Sapporo",
	// "Hybrid (Virtual + Hua Hin, Thailand)".
	// The text is a place only when each of its parts is a place or the host
	// of the event. Before the first date of a venue stands the name of the
	// event, so there the last part must be a known place, or the link is a
	// sign and the part before ends with a bracket: "Virtual and Augmented
	// Reality" stays a name. After the first date, and inside "Hybrid (...)",
	// a text that is no place is a hall: the word for the online part is
	// removed, and the hall stays a part of the venue.
	const ONLINE_ONLY = /^(?:online|virtual|live and on-demand|オンライン(?:開催)?)$/i;
	const HOST = /^(?:[A-Z][A-Za-z.'\-]*\s+){0,3}(?:University|Institute|College)(?:\s+of(?:\s+[A-Z][A-Za-z.'\-]*){1,3})?$/;
	const JAPANESE_HOST = /^[\u3040-\u30ff\u4e00-\u9fff]{2,12}(?:大学|学院|高専)$/;
	// The result is { place: text } for a place, { keep: text } for a hall,
	// and null when the part has no such form.
	function hybridPlace(part, afterDate, afterBracket) {
		let text = "", link = "", marked = false, m;
		if ((m = /^Hybrid\s*[(（]\s*(?:Virtual|Online)\s*(?:\+|&|\band\b)\s*(.+?)\s*[)）]$/i.exec(part))) { text = m[1]; marked = true; }
		else if ((m = /^Hybrid\s*[(（]\s*(.+?)\s*(?:\+|&|\band\b)\s*(?:Virtual|Online)\s*[)）]$/i.exec(part))) { text = m[1]; marked = true; }
		else if ((m = /^(.+?)\s*(\band\b|&|＆|\+|\/|／|・|及び)\s*(?:online|virtual|オンライン(?:開催)?)$/i.exec(part))) { text = m[1]; link = m[2]; }
		else if ((m = /^(?:online|virtual|オンライン)\s*(\/|／|&|＆|\+|・|\band\b)\s*(.+)$/i.exec(part))) { text = m[2]; link = m[1]; }
		else return null;
		const places = splitVenue(text);
		const placeLike = places.length > 0 && places.every((x) => isPlace(x) || HOST.test(x) || JAPANESE_HOST.test(x));
		if (marked || afterDate) return placeLike ? { place: text } : { keep: text };
		const last = places[places.length - 1] || "";
		const known = COUNTRIES.has(last) || CITIES.has(last) || REGIONS.has(last) || JAPANESE_TOWNS.has(last) ||
			/[市町村区]$/.test(last) || HOST.test(last) || JAPANESE_HOST.test(last);
		const sign = !/^and$/i.test(link);
		return placeLike && (known || (sign && afterBracket)) ? { place: text } : null;
	}

	const COUNTRIES = new Set(("USA,UK,Japan,Poland,China,Taiwan,Korea,Canada,Australia,Germany,France,Spain,Italy," +
		"Portugal,Austria,Switzerland,Netherlands,Belgium,Sweden,Norway,Finland,Greece,Turkey,Hungary,Serbia," +
		"Czech Republic,Singapore,Thailand,Vietnam,Indonesia,India,Bangladesh,Brazil,Mexico,Argentina").split(","));

	// Towns and regions that a venue may print without a country.
	const CITIES = new Set(("Amsterdam,Asahikawa,Athens,Atlanta,Bali,Baltimore,Bangkok,Barcelona,Basel,Beijing,Belgrade,Berlin," +
		"Birmingham,Boston,Brno,Budapest,Buenos Aires,Chicago,Chittagong,Copenhagen,Dhaka,Dublin,Edinburgh,Fukuoka,Gdańsk," +
		"Gdansk,Gdynia,Gifu,Hakodate,Hanoi,Hawaii,Hawai'i,Helsinki,Hiroshima,Hong Kong,Honolulu,Hualien,Istanbul,Jeju," +
		"Kitakyushu,Kitami,Krakow,Kraków,Kushiro,Kyoto,Leicester,Lisbon,Lodz,London,Macao,Madrid,Matsuyama,Melbourne," +
		"Montreal,Muroran,Nagaoka,Nagoya,Naha,Nara,New York,Obihiro,Okayama,Okinawa,Osaka,Oslo,Otaru,Paris,Poznan,Poznań," +
		"Prague,Rome,Sapporo,Seattle,Sendai,Seoul,Shanghai,Singapore,Stanford,Stockholm,Suzhou,Sydney,Taichung,Tainan," +
		"Taipei,Tampere,Tokyo,Toronto,Torun,Toruń,Toyama,Toyohashi,Trento,Tsukuba,Vancouver,Vienna,Warsaw,Warszawa,Wuhan," +
		"Yamaguchi,Yogyakarta,Łódź").split(","));

	// States, regions, islands and prefectures. The part before one of them
	// is a town ("Kohala Coast, Hawai'i", "Nusa Dua, Bali", "Chofu, Tokyo").
	const REGIONS = new Set(("Hawaii,Hawai'i,Hokkaido,Okinawa,Florida,California,Washington,Texas,Massachusetts,Scotland," +
		"England,Wales,Ontario,Quebec,British Columbia,Bavaria,Catalonia,Bali,Jeju,Hong Kong,New York,Tokyo,Osaka,Kyoto," +
		"Hiroshima,Fukuoka,Nara,Okayama,Yamaguchi,Toyama,Gifu").split(","));

	// Japanese towns that a venue may print without 市.
	const JAPANESE_TOWNS = new Set(("札幌,北見,函館,釧路,旭川,帯広,小樽,室蘭,網走,稚内,苫小牧,東京,横浜,千葉,仙台,新潟,金沢,名古屋," +
		"京都,大阪,神戸,奈良,広島,岡山,米子,松山,福岡,長崎,熊本,那覇,沖縄").split(","));

	// Book series and publishers that the venue of a conference paper may name.
	const SERIES_NAME = /^(?:Lecture Notes in [A-Z][A-Za-z ]+|Advances in Intelligent Systems and Computing|Communications in Computer and Information Science|Studies in Computational Intelligence)(?:\s*\([A-Z]{3,5}\))?$/;
	const PUBLISHER_NAME = /^[(（]?(Springer(?:-Verlag)?(?:\s+Berlin\s+Heidelberg)?|ACM(?:\s+Press)?|IEEE(?:\s+Press|\s+Computer\s+Society)?|AAAI\s+Press|IOS\s+Press|Elsevier|MIT\s+Press)[)）]?$/;
	const IEICE = "The Institute of Electronics, Information and Communication Engineers";

	function monthOf(text) {
		let m = /(?:19|20)\d{2}\s*年\s*(\d{1,2})\s*月/.exec(text);
		if (!m) m = /(?:19|20)\d{2}[./](\d{1,2})(?![\d])/.exec(text);
		if (!m) m = /\d{1,2}\.(\d{2})\.(?:19|20)\d{2}/.exec(text);
		if (m) {
			const n = parseInt(m[1], 10);
			return n >= 1 && n <= 12 ? MONTHS[n - 1] : "";
		}
		m = MONTH_RE.exec(text);
		return m ? m[1].slice(0, 3).toLowerCase() : "";
	}

	// Read the fields of a record from the venue text.
	function parseVenue(venue) {
		const out = { text: cleanVenue(venue) };
		let text = out.text.replace(/^In:?\s+(?=[A-Z\u3040-\u9fff"“])/, "");

		// "Decker, Sichman and Castelfranchi (eds.)" and "M. Giacobini et al. (Eds.): Title"
		let m = /^(.+?)\s*\(Eds?\.?\)\s*:\s*/i.exec(text);
		if (m && m[1].length < 80) {
			out.editor = m[1].replace(/\s+et al\.?$/i, " and others").replace(/\s*,\s*/g, " and ");
			text = text.slice(m[0].length);
		}

		// "講演論文集(2014.09) 北見, The Proceedings of ...": a date and a place inside the name.
		// The name is the text before the first comma outside brackets.
		const nameEnd = (splitVenue(text)[0] || "").length;
		text = text.replace(/[(（](?:19|20)\d{2}\.\d{1,2}[)）]\s*[\u4e00-\u9fff]{1,4}(?=\s*[,，])/,
			(all, at) => (at < nameEnd ? "" : all));
		// The publisher at the end of the venue of a technical report.
		if (text.endsWith(", " + IEICE)) { out.publisher = IEICE; text = text.slice(0, -IEICE.length - 2); }
		// "Springer-Verlag Lecture Notes in ...": the publisher is no part of the name.
		m = /^(Springer(?:-Verlag)?)\s+(?=Lecture Notes in\b)/.exec(text);
		if (m) { out.publisher = m[1]; text = text.slice(m[0].length); }

		let onlineOnly = /\bvirtual-only\b/i.test(text);
		let hybrid = false;
		const parts = [];
		const glued = new RegExp("^(.+?)\\s*[/ ]\\s*(" + MONTH_WORD + "\\.?\\s+\\d.*)$");
		let afterDate = false;    // a part with a known form (date, volume, pages) stood before
		splitVenue(text).forEach((part, i, all) => {
			if (i && ONLINE_ONLY.test(part)) { onlineOnly = true; return; }
			// "Hybrid, Tokyo, Japan" and "Tokyo, Japan (Hybrid)": the place stays.
			if (i && /^[(（]?hybrid[)）]?$/i.test(part)) { hybrid = true; return; }
			const marked = i ? /^(.+?)\s*[(（]\s*hybrid\s*[)）]$/i.exec(part) : null;
			if (marked) { hybrid = true; part = marked[1]; }
			const found = i ? hybridPlace(part, afterDate, /[)）]$/.test(all[i - 1])) : null;
			if (found && found.place) {
				hybrid = true;
				splitVenue(found.place).forEach((x) => {
					// "Nara Japan": a town and a country without a comma.
					const two = /^(.+)\s+(\S+)$/.exec(x);
					if (two && COUNTRIES.has(two[2]) && isPlace(two[1])) parts.push(two[1], two[2]);
					else parts.push(x);
				});
				return;
			}
			// "Sapporo Convention Center & Online": the hall stays a part of the venue.
			if (found) { hybrid = true; part = found.keep; }
			if (i && isMarker(part)) afterDate = true;
			// "Hawai'i August 27 - 29" and "Japan/September 2010": a date after a place without a comma.
			const g = i ? glued.exec(part) : null;
			if (g && (COUNTRIES.has(g[1]) || CITIES.has(g[1]))) { parts.push(g[1], g[2]); return; }
			parts.push(part);
		});
		// "2024, MDPI AG, Basel, Switzerland": the year is no part of the name.
		if (parts.length > 1 && /^(?:19|20)\d{2}$/.test(parts[0])) parts.shift();

		// Editors named in the middle of the venue.
		for (let i = 1; i < parts.length; i++) {
			const last = /^(?:and\s+)?(.+?)\s*\(eds?\.?\)$/i.exec(parts[i]);
			if (!last) continue;
			let from = i;
			while (from > 1 && /^\p{Lu}[\p{L}.'\- ]*$/u.test(parts[from - 1]) && parts[from - 1].split(/\s+/).length <= 3) from--;
			out.editor = parts.slice(from, i).concat(last[1]).join(" and ");
			parts.splice(from, i - from + 1);
			break;
		}

		// The name is the text before the first part with a known form.
		let end = 1;
		while (end < parts.length && !isMarker(parts[end])) end++;
		const nameParts = parts.slice(0, end);
		const restParts = parts.slice(end);

		// "..., Advances in Intelligent Systems and Computing, vol 1251. Springer, Cham": series and publisher.
		if (nameParts.length > 1 && SERIES_NAME.test(nameParts[nameParts.length - 1])) out.series = nameParts.pop();
		for (let i = 0; i < restParts.length; i++) {
			const pub = PUBLISHER_NAME.exec(restParts[i]);
			if (!pub) continue;
			if (!out.publisher) out.publisher = pub[1];
			restParts.splice(i, 1);
			if (restParts[i] === "Cham") restParts.splice(i, 1);   // the town of the publisher, not of the event
			break;
		}

		// Words about the form of the event are no part of its name.
		while (nameParts.length > 1 && NOT_IN_PERSON.test(nameParts[nameParts.length - 1])) nameParts.pop();

		// A place at the end of the name: "..., Suzhou, China" and "... (CAME 2017), Krakow".
		const lastName = nameParts[nameParts.length - 1];
		const japanesePlace = CJK.test(lastName) && !/[集会誌報告部号]$/.test(lastName);
		if (nameParts.length > 1 && isPlace(lastName) &&
				(COUNTRIES.has(lastName) || CITIES.has(lastName) || REGIONS.has(lastName) || japanesePlace ||
					/[)）]$/.test(nameParts[nameParts.length - 2]))) {
			let from = nameParts.length - 1;
			// Each step is tested by itself: a part joins the address when the
			// part after it is a country, a region or the letters of a state
			// ("Kohala Coast, Hawai'i", "Montréal, QC", "Washington, D.C."), or
			// when the part itself is a known town or country.
			const known = (x) => COUNTRIES.has(x) || CITIES.has(x);
			const wide = (x) => COUNTRIES.has(x) || REGIONS.has(x) || /^(?:[A-Z]\.?){2,3}$/.test(x);
			while (from > 1 && nameParts.length - from < 3 && !CJK.test(lastName) && isPlace(nameParts[from - 1]) &&
					(wide(nameParts[from]) || known(nameParts[from - 1]))) from--;
			out.address = nameParts.splice(from).join(", ");
		}
		// "..., Hokkaido University, Sapporo, Japan": the host is no part of the name either.
		// The same holds for "..., 関西学院大学".
		if (nameParts.length > 1 && (HOST.test(nameParts[nameParts.length - 1]) ||
				JAPANESE_HOST.test(nameParts[nameParts.length - 1]))) nameParts.pop();
		out.name = nameParts.join(", ");

		const rest = restParts.join(", ");
		out.rest = rest;

		m = /(?:^|[^A-Za-z])(?:Vol(?:ume)?\.?|v\.)\s*([A-Z]?\d+(?:-[A-Z0-9]+)*)(?![\w])/i.exec(rest);
		if (m) out.volume = m[1];
		m = /(?:^|[^A-Za-z])(?:No\.?|Number|Issue|Iss\.?)[.:]?\s*(\d+(?:[-–/]\d+)?)(?![\w-])(,\s*Part\s+[A-Z]\b)?/i.exec(rest.replace(/Paper\s+No\.\s*\S+/i, ""));
		if (m) out.number = m[1].replace("–", "-") + (m[2] ? m[2].replace(/,\s*/, ", ") : "");
		m = /(?:^|,\s)(\d+)\((\d+)\)(?=,|$)/.exec(rest);
		if (m && !out.volume) { out.volume = m[1]; out.number = m[2]; }
		m = /(?:^|,\s)(LNCS|LNAI)\s+(\d+)(?=,|$)/.exec(rest);
		if (m && !out.volume) { out.series = m[1]; out.volume = m[2]; }
		// "情処研報 2025-SI-3, Vol.2025-SI-3": the volume is no part of the name. A plain number stays ("... 2019, Vol. 2019").
		if (out.volume && out.volume.includes("-") && out.name.endsWith(" " + out.volume)) {
			out.name = out.name.slice(0, -out.volume.length - 1).trim();
		}

		// "pp. 30-49 (194-213)": the pages inside a special issue, and in brackets the pages of the volume.
		// The bracket is a page range only when it is as long as the first range ("(2007-12)" is a date).
		m = /(?:^|[^A-Za-z])pp?\.?\s*(\d+)\s*[-–]\s*(\d+)\s*\((\d+)\s*[-–]\s*(\d+)\)/.exec(rest);
		if (m && m[4] - m[3] === m[2] - m[1] && m[4] - m[3] > 0) m = [m[0], m[3], m[4]];
		else m = /(?:^|[^A-Za-z])pp?\.?\s*(\d+)\s*[-–—‐−~]\s*(\d+)/.exec(rest);
		if (m) { out.pages = m[1] + "--" + m[2]; out.pageFrom = parseInt(m[1], 10); out.pageTo = parseInt(m[2], 10); }
		else {
			m = /(?:^|[^A-Za-z])pp?\.\s*(\d+)(?![\d\-–])/.exec(rest);
			if (m) out.pages = m[1];
		}
		m = /(?:^|[^A-Za-z])(\d+)\s+pages\b/.exec(rest);
		if (m) out.numpages = m[1];

		m = /(?:^|[^A-Za-z])((?:paper\s*ID|article\s*ID|ID\.|Paper\s+No\.|Article)\s*[:.]?\s*)([A-Za-z0-9][\w-]*)/i.exec(rest);
		if (m) { out.paperId = m[2]; out.paperIdText = (m[1] + m[2]).replace(/\s+/g, " ").replace(/^p/, "P").replace(/^a/, "A").replace(/^paperID/i, "Paper ID"); }

		m = /(?:^|[^A-Za-z0-9])ISBN[:\s]*([\d][\d\-\s]{8,16}[\dXx])/i.exec(out.text);
		if (m) out.isbn = m[1].replace(/\s+/g, "");

		// The number of a technical report after its pages: "pp.39-42 ME2007-204".
		m = /(?:^|[^A-Za-z])pp?\.?\s*\d+\s*[-–]\s*\d+\s+([A-Z]{1,6}\d{2,4}-\d+)(?=,|$)/.exec(rest);
		if (m) out.reportNumber = m[1];
		// The number of a presentation: "A3-1", and "1-2" before a full date ("1-2, 2025.03.03").
		if (restParts.length && /^[A-Z]\d+-\d+$/.test(restParts[0])) out.presentation = restParts[0];
		else if (restParts.length > 1 && /^\d{1,2}-\d{1,2}$/.test(restParts[0]) &&
				/^(?:19|20)\d{2}[./]\d{1,2}[./]\d{1,2}/.test(restParts[1])) out.presentation = restParts[0];

		const issue = restParts.find((part) => /^(?:Editorial to )?(?:Special|Thematic) Issue\b/.test(part));
		// A venue in two languages: the note ends where the Japanese text begins.
		if (issue) out.issueNote = issue.replace(/[.。]\s*[\u3040-\u30ff\u4e00-\u9fff].*$/, "");

		out.month = monthOf(rest);

		// A place after the name: the clean end of the last run of parts without a known form.
		// An event that was held online has no place.
		if (!out.address) {
			let stop = restParts.length;
			while (stop > 0 && (isMarker(restParts[stop - 1]) || /^[(（].*[)）]$/.test(restParts[stop - 1]))) stop--;
			let start = stop;
			while (start > 0 && !isMarker(restParts[start - 1])) start--;
			const online = restParts.slice(start, stop).some((part) => /\b(?:online|virtual|hybrid)\b|オンライン/i.test(part));
			let from = stop;
			while (from > start && stop - from < 3 && isPlace(restParts[from - 1])) from--;
			if (from < stop && !online) out.address = restParts.slice(from, stop).join(", ");
			// "2020年2月26日，札幌市，北海道大学 情報科学研究院7−15": a town before the name of a hall.
			if (!out.address && !online && start < stop) {
				const town = (part) => isPlace(part) && (COUNTRIES.has(part) || CITIES.has(part) ||
					JAPANESE_TOWNS.has(part) || /[市町村区]$/.test(part));
				let to = start;
				while (to < stop && to - start < 3 && town(restParts[to])) to++;
				if (to > start) out.address = restParts.slice(start, to).join(", ");
			}
		}
		if (onlineOnly && !hybrid) delete out.address;
		return out;
	}

	// ---- Records -----------------------------------------------

	function absoluteUrl(url) {
		const u = String(url || "").replace(/\s+/g, "");
		if (/^[a-z][a-z0-9+.\-]*:/i.test(u)) return u;
		return SITE + u.replace(/^\.?\//, "");
	}

	const OFFICIAL = [/doi\.org/i, /link\.springer/i, /sciencedirect/i, /mdpi\.com/i, /aclanthology/i,
		/ieeexplore/i, /tandfonline/i, /onlinelibrary\.wiley/i, /dl\.acm\.org/i];
	// Material beside the publication. Its address is not the address of the publication.
	const BESIDE = /^(?:slides|cover slide|poster|infographics|recording|brochure|certificate|title page|model @|dataset @|zenodo|huggingface|github|pypi|online demo)|\(publisher\)$/i;

	// The page of a shop is not the address of a book.
	const SHOP = /amazon\.|amzn\.|\/\/a\.co\/|kinokuniya|rakuten|hmv\.co|7net|omni7|exlibris/i;

	// The address of the entry itself: an official page first, then the first link of the entry.
	// - A video is the address of a talk, of a podcast and of a recording on YouTube.
	// - An announcement is the address of a talk, and of no other entry.
	// - The page of the host of a talk is no address of the talk. The label of
	//   such a link is a part of the venue ("Brown Bag Lecture Series").
	function bestUrl(p) {
		const venue = String(p.venue || "").toLowerCase();
		const talk = p.type === "talk";
		const links = Array.isArray(p.links) ? p.links : [];
		const own = links.filter((l) => {
			if (!l || !l.url || /^images\//i.test(l.url) || SHOP.test(l.url)) return false;
			const label = String(l.label || "");
			if (BESIDE.test(label)) return false;
			if (/^video/i.test(label)) return talk || /podcast|youtube/.test(venue);
			if (/announcement/i.test(label)) return talk;
			if (talk && label.length > 3 && venue.includes(label.toLowerCase())) return false;
			return true;
		});
		for (const re of OFFICIAL) {
			const hit = own.find((l) => re.test(l.url));
			if (hit) return absoluteUrl(hit.url);
		}
		return own.length ? absoluteUrl(own[0].url) : "";
	}

	function entryType(p, v) {
		switch (p.type) {
			case "journal": return "article";
			case "conference":
			case "local": return "inproceedings";
			case "book": return /^(?:Book\s+)?Chapter in\b|^In:?\s/i.test(v.text) ? "incollection" : "book";
			case "dissertation": return /master|修士/i.test(v.text) ? "mastersthesis" : "phdthesis";
			case "other": return v.volume && v.name ? "article" : "misc";
			default: return "misc";   // talk, patent
		}
	}

	function record(p, key) {
		if (p.bibtex) return String(p.bibtex).trim();
		const v = parseVenue(p.venue);
		const type = entryType(p, v);
		const authors = splitAuthors(p.authors);
		const fields = [];
		const add = (name, value, raw) => {
			if (value == null || value === "") return;
			fields.push("  " + name + " = " + (raw ? value : "{" + value + "}"));
		};
		const text = (name, value) => add(name, value ? texEscape(value) : "");

		add(authors.role === "editors" ? "editor" : "author", authors.names.map(bibName).join(" and "));
		add("title", bibTitle(p.title));
		if (p.title_alt) add("titleaddon", bibTitle(p.title_alt));

		const notes = [];
		if (type === "article") {
			text("journal", v.name.replace(/\s*\((?=[^)\s]*[A-Z][^)\s]*[A-Z])[A-Za-z&\-]+\)$/, ""));
			text("volume", v.volume);
			text("number", v.number);
			if (v.paperId && /^\d+$/.test(v.paperId) && (!v.pages || v.pageFrom === 1)) {
				// A paper with an article number: the number stands in the place of the pages.
				add("pages", v.paperId);
				if (v.pageTo) add("numpages", String(v.pageTo));
				else add("numpages", v.numpages);
			} else {
				add("pages", v.pages);
				if (v.paperIdText) notes.push(v.paperIdText);
			}
			if (v.issueNote) notes.push(v.issueNote);
		} else if (type === "inproceedings" || type === "incollection") {
			text("booktitle", v.name.replace(/^(?:Book\s+)?Chapter in\s+/i, ""));
			add("editor", v.editor);
			text("series", v.series);
			text("volume", v.volume);
			text("number", v.number);
			add("pages", v.pages);
			text("publisher", v.publisher);
			text("address", v.address);
			text("isbn", v.isbn);
			if (v.paperIdText) notes.push(v.paperIdText);
			if (v.presentation) notes.push("Presentation " + v.presentation);
			if (v.reportNumber) notes.push("Report " + v.reportNumber);
		} else if (type === "book") {
			// "IGI (publ. November 2018)" and "森北出版 (2016/6/18)": the date is no part of the name.
			text("publisher", v.name.replace(/\s*[(（](?:publ\.?[^)）]*|\d{4}[\/.]\d{1,2}(?:[\/.]\d{1,2})?)[)）]\.?$/i, ""));
			text("address", v.address);
			text("isbn", v.isbn);
		} else if (type === "phdthesis" || type === "mastersthesis") {
			const school = splitVenue(v.text).find((part) => /University|Institute|College|School|大学/.test(part));
			text("school", school || v.name);
			text("address", v.address);
		} else {
			text("howpublished", v.text);
		}
		const month = v.month || (type === "book" ? monthOf(v.text) : "");
		if (month) add("month", month, true);
		add("year", p.year ? String(p.year) : "");

		if (p.note) notes.push(p.note);
		text("note", notes.join("; "));

		const doi = String(p.doi || "").replace(/\s+/g, "");
		add("doi", doi);
		if (!doi) add("url", bestUrl(p));

		return "@" + type + "{" + key + ",\n" + fields.join(",\n") + "\n}";
	}

	// All records at once: { keys: {id: key}, records: {id: record} }.
	function build(pubs) {
		const k = keys(pubs);
		const records = {};
		// A fault in one entry costs only the record of that entry.
		pubs.forEach((p) => {
			try { records[p.id] = record(p, k[p.id]); }
			catch (err) { records[p.id] = ""; }
		});
		return { keys: k, records: records };
	}

	// The text of a .bib file with the records of the given entries, in the given
	// order. built is the result of build() for the whole list, so every key is
	// the key that the list shows. info.filter describes the choice of the
	// entries and info.date is the day of the download; both go into comment
	// lines at the top. The text is plain UTF-8 and begins without a byte order mark.
	function file(pubs, built, info) {
		const oneLine = (v) => String(v == null ? "" : v).replace(/[\r\n]+/g, " ").trim();
		const records = [];
		(pubs || []).forEach((p) => {
			const rec = built && built.records ? built.records[p.id] : "";
			if (rec) records.push(rec);
		});
		const head = [
			"% Publications of Michal Ptaszynski",
			"% Source: " + SITE + "publications.htm",
			"% Filter: " + (oneLine(info && info.filter) || "all entries"),
			"% Date: " + oneLine(info && info.date),
			"% Entries: " + records.length,
		];
		return head.join("\n") + "\n\n" + records.join("\n\n") + "\n";
	}

	return {
		SITE: SITE, build: build, record: record, keys: keys, explicitKey: explicitKey, file: file,
		parseVenue: parseVenue, splitAuthors: splitAuthors, bibAuthors: bibAuthors, bibName: bibName,
		bibTitle: bibTitle, texEscape: texEscape, ascii: ascii, notAnAddress: notAnAddress,
	};
});

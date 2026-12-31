/* ============================================================
   Michal Ptaszynski — site script
   - Injects shared header / nav / footer into every page
   - Manages dark-mode toggle (the system setting applies until the visitor clicks)
   - Site search over the pages and the publications, the changing portrait
     with its pause control, the link from a citation to its entry (Research pages)
   - window.sitePubs: the search rules of the publication list, shared with
     publications.htm
   - Keeps copyright year fresh
   - Visitor statistics: one request per page view to the counter, switched
     off while COUNTER_CODE is empty, with a note in the footer
   - Multilingual (EN / JA / PL) — the page declares its language
     via <html lang="…">. The language switch finds the other versions
     from the folder of the page (root, ja/, pl/) and TRANSLATED_PAGES.

   To add a new page to the nav, edit NAV_ITEMS below.
   To translate a new page in JA or PL: create a sibling under /ja/
   or /pl/ and add its filename to TRANSLATED_PAGES here and in
   scripts/check_site.py. scripts/build.py writes the hreflang links.
   ============================================================ */

(function () {
	"use strict";

	const I18N = {
		en: {
			brand: "Michal Ptaszynski",
			role: "Affective Computing · NLP · HCI",
			brandAria: "Michal Ptaszynski — home",
			nav: { home: "Home", profile: "Profile", research: "Research",
			       publications: "Publications", demos: "Demos", photos: "Photos", contact: "Contact" },
			skipLink: "Skip to content",
			themeToggle: "Toggle light / dark",
			themeToDark: "Switch to the dark theme",
			themeToLight: "Switch to the light theme",
			navLabel: "Main menu",
			close: "Close",
			langLabel: "Language",
			notTranslated: "Only available in English",
			copyright: "© 2010–{year} Michal Ptaszynski",
			quoteCite: "— Shakespeare, <i>Othello</i>, 4.2",
			search: "Search",
			searchPlaceholder: "Search the site…",
			searchHint: "press <kbd>/</kbd> anywhere to search",
			searchNothing: "No matches.",
			searchUnavailable: "The search is not available at the moment.",
			searchNavigate: "navigate",
			searchOpen: "open",
			portraitPause: "Pause the changing portrait",
			portraitPlay: "Let the portrait change again",
			citeLink: "→ in Publications",
			citeTitle: "Open this entry in the publication list",
			searchInPubs: "Search publications for",
			searchAllPubs: "All {n} matching publications",
			linksChecked: "Links last checked: {date}.",
			linksMonthly: "Links are checked once a month.",
			linksReport: "Report",
			linksHistory: "History of the checks",
			citedBy: "Cited by {n}",
			citedTip: "Citations counted by {source}, as of {date}.",
			citedOther: "{source}: {n}.",
			citedLine: "Citations: {n} · h-index: {h} · counted for {found} of {all} entries · {source}, {date}.",
			citedLineOther: "{source}: {n} citations for {found} entries.",
			citedLineScholar: "Citations: {n} · h-index: {h} · i10-index: {i} · source: {link}, {date}.",
			citedScholar: "Google Scholar counts more:",
			citedScholarLink: "Google Scholar profile",
			sortLabel: "Order of the list",
			sortType: "By type and year",
			sortCited: "Most cited",
			gallery: {
				photos: "{n} photos", photo: "1 photo",
				back: "All galleries",
				open: "Open photo {n} of {total}",
				alt: "Photo {n} of {total}: {title}",
				counter: "{n} / {total}",
				prev: "Previous photo", next: "Next photo", close: "Close",
				viewer: "Photo viewer",
				unknown: "This page has no gallery with the address “{id}”. All galleries are listed below.",
				noData: "The list of the galleries could not be loaded.",
				offline: "The photos of these galleries are not online yet.",
				external: "external album",
				months: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
			},
		},
		ja: {
			brand: "ミハウ・プタシンスキ",
			role: "感情情報処理・自然言語処理・HCI",
			brandAria: "ミハウ・プタシンスキ — ホーム",
			nav: { home: "ホーム", profile: "プロフィール", research: "研究",
			       publications: "業績", demos: "デモ", photos: "写真", contact: "連絡先" },
			skipLink: "本文へスキップ",
			themeToggle: "ライト・ダークモード切替",
			themeToDark: "ダークモードに切り替え",
			themeToLight: "ライトモードに切り替え",
			navLabel: "メインメニュー",
			close: "閉じる",
			langLabel: "言語",
			notTranslated: "英語版のみ",
			copyright: "© 2010–{year} ミハウ・プタシンスキ",
			quoteCite: "— シェイクスピア『オセロー』 第4幕 第2場",
			search: "サイト内検索",
			searchPlaceholder: "サイト内を検索…",
			searchHint: "<kbd>/</kbd> キーで検索",
			searchNothing: "該当なし。",
			searchUnavailable: "現在、検索を利用できません。",
			searchNavigate: "移動",
			searchOpen: "開く",
			portraitPause: "写真の切り替えを一時停止",
			portraitPlay: "写真の切り替えを再開",
			citeLink: "→ 業績一覧で見る",
			citeTitle: "業績一覧ページでこの文献を表示",
			searchInPubs: "業績ページで検索",
			searchAllPubs: "該当する業績 {n} 件をすべて表示",
			linksChecked: "リンクの最終確認日：{date}",
			linksMonthly: "リンクは月に一度確認されます。",
			linksReport: "レポート",
			linksHistory: "確認の履歴",
			citedBy: "被引用数 {n}",
			citedTip: "{source}による被引用数（{date}現在）。",
			citedOther: "{source}：{n}。",
			citedLine: "被引用数：{n} · h指数：{h} · 全{all}件のうち{found}件で集計 · {source}、{date}。",
			citedLineOther: "{source}：{found}件で被引用数{n}。",
			citedLineScholar: "被引用数：{n} · h指数：{h} · i10指数：{i} · 出典：{link}、{date}。",
			citedScholar: "Google Scholarの被引用数はこれより多くなります：",
			citedScholarLink: "Google Scholarのプロフィール",
			sortLabel: "一覧の並び順",
			sortType: "種類・年順",
			sortCited: "被引用数順",
			gallery: {
				photos: "写真{n}枚", photo: "写真1枚",
				back: "ギャラリー一覧",
				open: "写真 {n} / {total} を開く",
				alt: "写真 {n} / {total}：{title}",
				counter: "{n} / {total}",
				prev: "前の写真", next: "次の写真", close: "閉じる",
				viewer: "写真ビューア",
				unknown: "「{id}」というアドレスのギャラリーはありません。以下に全ギャラリーを表示します。",
				noData: "ギャラリーの一覧を読み込めませんでした。",
				offline: "これらのギャラリーの写真はまだ公開されていません。",
				external: "外部アルバム",
				months: null,
			},
		},
		pl: {
			brand: "Michał Ptaszyński",
			role: "Obliczenia afektywne · NLP · HCI",
			brandAria: "Michał Ptaszyński — strona główna",
			nav: { home: "Strona główna", profile: "Profil", research: "Badania",
			       publications: "Publikacje", demos: "Dema", photos: "Zdjęcia", contact: "Kontakt" },
			skipLink: "Przejdź do treści",
			themeToggle: "Przełącz tryb jasny / ciemny",
			themeToDark: "Włącz tryb ciemny",
			themeToLight: "Włącz tryb jasny",
			navLabel: "Menu główne",
			close: "Zamknij",
			langLabel: "Język",
			notTranslated: "Dostępne tylko po angielsku",
			copyright: "© 2010–{year} Michał Ptaszyński",
			quoteCite: "— Szekspir, <i>Otello</i>, akt 4, scena 2",
			search: "Szukaj",
			searchPlaceholder: "Szukaj na stronie…",
			searchHint: "naciśnij <kbd>/</kbd>",
			searchNothing: "Brak wyników.",
			searchUnavailable: "Wyszukiwanie jest chwilowo niedostępne.",
			searchNavigate: "wybór",
			searchOpen: "otwórz",
			portraitPause: "Zatrzymaj zmianę zdjęć",
			portraitPlay: "Wznów zmianę zdjęć",
			citeLink: "→ w Publikacjach",
			citeTitle: "Pokaż tę pozycję na liście publikacji",
			searchInPubs: "Szukaj w publikacjach",
			searchAllPubs: "Wszystkie pasujące publikacje ({n})",
			linksChecked: "Ostatnie sprawdzenie linków: {date}.",
			linksMonthly: "Linki są sprawdzane raz w miesiącu.",
			linksReport: "Raport",
			linksHistory: "Historia sprawdzeń",
			citedBy: "Cytowania: {n}",
			citedTip: "Liczba cytowań według {source}, stan na {date}.",
			citedOther: "{source}: {n}.",
			citedLine: "Cytowania: {n} · indeks h: {h} · policzone dla {found} z {all} pozycji · {source}, {date}.",
			citedLineOther: "{source}: {n} cytowań dla {found} pozycji.",
			citedLineScholar: "Cytowania: {n} · indeks h: {h} · indeks i10: {i} · źródło: {link}, {date}.",
			citedScholar: "Google Scholar podaje więcej cytowań:",
			citedScholarLink: "profil w Google Scholar",
			sortLabel: "Kolejność listy",
			sortType: "Według typu i roku",
			sortCited: "Najczęściej cytowane",
			gallery: {
				photos: "Zdjęć: {n}", photo: "1 zdjęcie",
				back: "Wszystkie galerie",
				open: "Otwórz zdjęcie {n} z {total}",
				alt: "Zdjęcie {n} z {total}: {title}",
				counter: "{n} / {total}",
				prev: "Poprzednie zdjęcie", next: "Następne zdjęcie", close: "Zamknij",
				viewer: "Przeglądarka zdjęć",
				unknown: "Na tej stronie nie ma galerii o adresie „{id}”. Poniżej znajduje się lista wszystkich galerii.",
				noData: "Nie udało się wczytać listy galerii.",
				offline: "Zdjęcia z tych galerii nie są jeszcze dostępne online.",
				external: "album zewnętrzny",
				months: ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"],
			},
		},
	};

	// Nav items by id (labels come from I18N.nav).
	const NAV_ITEMS = [
		{ id: "home",         href: "index.html" },
		{ id: "profile",      href: "profile.htm" },
		{ id: "research",     href: "research.htm" },
		{ id: "publications", href: "publications.htm" },
		{ id: "demos",        href: "demos.htm" },
		{ id: "photos",       href: "photos.htm" },
		{ id: "contact",      href: "contact.htm" },
	];

	// Pages that have /ja/ and /pl/ translations. From a translated page,
	// only these resolve within the same /ja/ folder; everything else
	// needs to walk up one level back to the EN root.
	const TRANSLATED_PAGES = new Set([
		"index.html", "contact.htm",
		"profile.htm", "research.htm", "demos.htm", "teaching.htm",
	]);

	const LANG_ORDER = ["en", "ja", "pl"];
	const LANG_LABEL = { en: "EN", ja: "日本語", pl: "PL" };

	const QUOTE_TEXT = "I understand a fury in your words, but not your words.";

	/* ----- Helpers ----- */

	function currentLang() {
		const l = (document.documentElement.getAttribute("lang") || "en").split("-")[0];
		return I18N[l] ? l : "en";
	}

	function t() { return I18N[currentLang()]; }

	// Strings for the scripts of single pages (photos.htm reads the "gallery" block).
	window.siteStrings = function (lang) { return I18N[lang] || t(); };
	window.siteLang = currentLang;

	function currentPageName() {
		const p = location.pathname.split("/").pop();
		return p || "index.html";
	}

	function escapeAttr(s) {
		return String(s).replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
	}

	function inSubdir() {
		// True if this page lives one level below the site root (admin, repository, etc.)
		// — i.e. nav hrefs need a "../" prefix to reach root pages.
		// Reads <html data-site-depth="N"> or <body data-site-depth="N">; defaults to 0
		// for EN root pages.
		const dom = document.documentElement;
		const body = document.body;
		const explicit = dom.getAttribute("data-site-depth") ||
		                 (body && body.getAttribute("data-site-depth"));
		if (explicit != null) return parseInt(explicit, 10) > 0;
		// JA/PL handled by language fallthrough below
		return false;
	}

	function navHrefFor(item) {
		// From an EN root page, hrefs are bare filenames.
		// From a /ja/ or /pl/ page, untranslated items need "../".
		// From other subdirs (admin/, repository/), all items need "../".
		if (currentLang() === "en") {
			return inSubdir() ? "../" + item.href : item.href;
		}
		return TRANSLATED_PAGES.has(item.href) ? item.href : "../" + item.href;
	}

	// The address of this page in each language, from the folder of the page:
	// English pages stand in the root, the translated ones in ja/ and pl/. A page
	// outside TRANSLATED_PAGES exists once, so it has no other version.
	function readAlternates() {
		const out = {};
		const lang = currentLang();
		const name = currentPageName();
		// admin/index.html and the error page (which has a <base>) are no menu pages.
		if (!TRANSLATED_PAGES.has(name) || (lang === "en" && inSubdir()) || document.querySelector("base[href]")) return out;
		LANG_ORDER.forEach(code => {
			if (code === lang) return;
			if (lang === "en") out[code] = code + "/" + name;
			else out[code] = code === "en" ? "../" + name : "../" + code + "/" + name;
		});
		return out;
	}

	/* ----- Header / nav ----- */

	function renderHeader() {
		const lang = currentLang();
		const s = t();
		const cur = currentPageName();
		const alts = readAlternates();

		// A page in another folder (admin/) has the file name index.html too, so
		// only a page that stands beside the menu pages counts as one of them.
		const besideMenu = lang !== "en" || !inSubdir();
		const navHtml = NAV_ITEMS.map(it => {
			const active = besideMenu && it.href === cur ? ' aria-current="page"' : "";
			return `<a href="${escapeAttr(navHrefFor(it))}"${active}>${s.nav[it.id]}</a>`;
		}).join("");

		const langButtons = LANG_ORDER.map(code => {
			const label = LANG_LABEL[code];
			const isActive = code === lang;
			if (isActive) {
				return `<button type="button" class="lang-btn is-active" aria-pressed="true" lang="${code}">${label}</button>`;
			}
			const href = alts[code];
			if (href) {
				return `<a class="lang-btn" href="${escapeAttr(href)}" lang="${code}" hreflang="${code}">${label}</a>`;
			}
			return `<button type="button" class="lang-btn" lang="${code}" title="${escapeAttr(s.notTranslated)}" disabled>${label}</button>`;
		}).join("");

		return `
		<a class="skip-link" href="#main">${s.skipLink}</a>
		<header class="site-header">
			<div class="site-header__inner">
				<a class="site-brand" href="${navHrefFor({id:'home', href:'index.html'})}" title="${escapeAttr(s.brandAria)}">
					<span class="site-brand__name">${s.brand}</span>
					<span class="site-brand__role">${s.role}</span>
				</a>
				<nav class="site-nav" aria-label="${escapeAttr(s.navLabel)}">${navHtml}</nav>
				<div class="site-utility">
					<button class="site-search-btn" type="button" aria-label="${escapeAttr(s.search)}" aria-haspopup="dialog" title="${escapeAttr(s.search)} ( / )">
						<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
							<circle cx="11" cy="11" r="7"/>
							<line x1="21" y1="21" x2="16.65" y2="16.65"/>
						</svg>
					</button>
					<button class="theme-toggle" type="button" aria-label="${escapeAttr(s.themeToggle)}" title="${escapeAttr(s.themeToggle)}">
						<svg class="icon-sun" viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true">
							<circle cx="12" cy="12" r="4"/>
							<g stroke="currentColor" stroke-width="2" stroke-linecap="round">
								<line x1="12" y1="2" x2="12" y2="4"/>
								<line x1="12" y1="20" x2="12" y2="22"/>
								<line x1="2" y1="12" x2="4" y2="12"/>
								<line x1="20" y1="12" x2="22" y2="12"/>
								<line x1="4.2" y1="4.2" x2="5.6" y2="5.6"/>
								<line x1="18.4" y1="18.4" x2="19.8" y2="19.8"/>
								<line x1="4.2" y1="19.8" x2="5.6" y2="18.4"/>
								<line x1="18.4" y1="5.6" x2="19.8" y2="4.2"/>
							</g>
						</svg>
						<svg class="icon-moon" viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true">
							<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
						</svg>
					</button>
					<div class="lang-switcher" role="group" aria-label="${escapeAttr(s.langLabel)}">${langButtons}</div>
				</div>
			</div>
		</header>`;
	}

	/* ----- Footer ----- */

	function renderFooter() {
		const year = new Date().getFullYear();
		const s = t();
		return `
		<footer class="site-footer">
			<div class="site-footer__inner">
				<p class="site-footer__copy">${s.copyright.replace("{year}", year)}</p>
				<p class="site-footer__quote">
					<em lang="en">“${QUOTE_TEXT}”</em>
					<span class="site-footer__cite">${s.quoteCite}</span>
				</p>${renderCounterNote()}
			</div>
		</footer>`;
	}

	/* ----- Visitor statistics -----
	   The count of page views is switched off while COUNTER_CODE is empty.
	   The value is the code of the site at GoatCounter and must equal
	   counter.code in assets/site.json (scripts/check_site.py compares them).
	   With a code, a page view sends one request to the counter. No request
	   is sent when the browser sends Do Not Track or Global Privacy Control,
	   on the pages under admin/, on localhost and from a local file, inside a
	   frame, and after the visitor has switched the count off in the note of
	   the footer. The request carries the path of the page without its query,
	   the title, the page that the visitor came from (without its query, and
	   only when it belongs to another site), and the width of the screen. No
	   script of the counter is loaded and no cookie is set. The footer shows
	   the note only while the count is active. See scripts/README.md, part
	   "Visitor statistics". */
	const COUNTER_CODE = "ptaszynski";
	const COUNTER_SKIP_KEY = "skipgc";
	const COUNTER_SITE = "https://www.goatcounter.com";

	const COUNTER_I18N = {
		en: {
			title: "Visitor statistics",
			text: "This site counts page views with {service}. The count sets no cookie. The service records the address and the title of the page, the page that the visitor came from, the browser, the system, the language, the screen width and the country. A browser that sends Do Not Track or Global Privacy Control is not counted.",
			counted: "Visits from this browser are counted.",
			notCounted: "Visits from this browser are not counted.",
			turnOff: "Do not count my visits",
			turnOn: "Count my visits again",
		},
		ja: {
			title: "アクセス統計",
			text: "このサイトでは {service} でページの閲覧数を数えています。クッキーは使いません。記録されるのは、ページのアドレスとタイトル、参照元のページ、ブラウザ、OS、言語、画面の幅、国です。Do Not Track または Global Privacy Control を送信するブラウザからの閲覧は数えません。",
			counted: "このブラウザからの閲覧は数えられています。",
			notCounted: "このブラウザからの閲覧は数えられていません。",
			turnOff: "自分の閲覧を数えない",
			turnOn: "自分の閲覧をもう一度数える",
		},
		pl: {
			title: "Statystyki odwiedzin",
			text: "Ta strona liczy odsłony za pomocą {service}. Licznik nie zapisuje plików cookie. Usługa rejestruje adres i tytuł strony, stronę, z której przyszedł odwiedzający, przeglądarkę, system, język, szerokość ekranu i kraj. Przeglądarka, która wysyła sygnał Do Not Track lub Global Privacy Control, nie jest liczona.",
			counted: "Odwiedziny z tej przeglądarki są liczone.",
			notCounted: "Odwiedziny z tej przeglądarki nie są liczone.",
			turnOff: "Nie licz moich odwiedzin",
			turnOn: "Licz ponownie moje odwiedziny",
		},
	};

	function counterCode() {
		return /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(COUNTER_CODE) ? COUNTER_CODE : "";
	}

	function counterAdminPage() {
		return /(^|\/)admin(\/|$)/.test(location.pathname);
	}

	function counterLocal() {
		return location.protocol === "file:" ||
			/(^localhost$|\.localhost$|^127\.|^10\.|^172\.(1[6-9]|2[0-9]|3[01])\.|^192\.168\.|^0\.0\.0\.0$|^\[?::1\]?$)/.test(location.hostname);
	}

	function counterSignal() {
		const n = navigator;
		return n.doNotTrack === "1" || window.doNotTrack === "1" || n.msDoNotTrack === "1" || n.globalPrivacyControl === true;
	}

	function counterSwitchedOff() {
		try { return localStorage.getItem(COUNTER_SKIP_KEY) === "t"; } catch (e) { return false; }
	}

	function counterActive() {
		return !!counterCode() && !counterAdminPage();
	}

	function renderCounterNote() {
		if (!counterActive()) return "";
		const c = COUNTER_I18N[currentLang()];
		const service = `<a href="${COUNTER_SITE}" rel="noopener">GoatCounter</a>`;
		return `
				<details class="site-footer__stats">
					<summary>${c.title}</summary>
					<p>${c.text.replace("{service}", service)}</p>
					<p><span data-counter="state"></span> <button type="button" class="site-footer__stats-button" data-counter="toggle" hidden></button></p>
				</details>`;
	}

	function bindCounterNote() {
		const state = document.querySelector('[data-counter="state"]');
		const button = document.querySelector('[data-counter="toggle"]');
		if (!state || !button) return;
		const c = COUNTER_I18N[currentLang()];
		const draw = () => {
			const off = counterSwitchedOff();
			const signal = counterSignal() || counterLocal();
			state.textContent = (off || signal) ? c.notCounted : c.counted;
			button.textContent = off ? c.turnOn : c.turnOff;
			button.hidden = signal;
		};
		button.addEventListener("click", () => {
			try {
				if (counterSwitchedOff()) localStorage.removeItem(COUNTER_SKIP_KEY);
				else localStorage.setItem(COUNTER_SKIP_KEY, "t");
			} catch (e) { /* private mode: the choice cannot be stored */ }
			draw();
		});
		draw();
	}

	function countPageView() {
		const code = counterCode();
		if (!code || counterAdminPage() || counterLocal() || counterSignal() || counterSwitchedOff()) return;
		if (window !== window.parent) return;
		const send = () => {
			let from = "";
			try {
				const r = new URL(document.referrer);
				if (r.host !== location.host) from = r.origin + r.pathname;
			} catch (e) { /* no referrer */ }
			const data = {
				// "/ja/" and "/ja/index.html" are one page.
				p: location.pathname.replace(/(^|\/)index\.html$/, "$1").slice(0, 200) || "/",
				t: document.title.slice(0, 200),
				r: from.slice(0, 300),
				s: window.screen ? window.screen.width : "",
				b: navigator.webdriver ? 153 : "",
				rnd: Math.random().toString(36).slice(2, 7),
			};
			const query = Object.keys(data)
				.filter((k) => data[k] !== "" && data[k] !== null && data[k] !== undefined)
				.map((k) => k + "=" + encodeURIComponent(data[k])).join("&");
			const img = new Image();
			img.referrerPolicy = "no-referrer";
			img.src = "https://" + code + ".goatcounter.com/count?" + query;
		};
		// A page that the browser loads ahead of a visit is counted when it is shown.
		if (!("visibilityState" in document) || document.visibilityState === "visible") { send(); return; }
		const wait = () => {
			if (document.visibilityState !== "visible") return;
			document.removeEventListener("visibilitychange", wait);
			send();
		};
		document.addEventListener("visibilitychange", wait);
	}

	/* ----- Theme -----
	   A small script in the <head> of every page sets data-theme before the
	   page is drawn: the stored choice of the visitor, or the setting of the
	   system. The choice is stored only after a click on the button. Without a
	   stored choice the page follows the system, also when the system changes
	   (for example to the dark mode in the evening). */

	function storedTheme() {
		try {
			const saved = localStorage.getItem("theme");
			return saved === "light" || saved === "dark" ? saved : null;
		} catch (e) { return null; }
	}

	function systemTheme() {
		return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
	}

	function applyTheme(theme) {
		document.documentElement.dataset.theme = theme;
		const btn = document.querySelector(".theme-toggle");
		if (btn) {
			const s = t();
			const label = theme === "dark" ? s.themeToLight : s.themeToDark;
			btn.setAttribute("aria-label", label);
			btn.setAttribute("title", label);
		}
	}

	function initTheme() {
		applyTheme(storedTheme() || systemTheme());
		if (!window.matchMedia) return;
		const query = window.matchMedia("(prefers-color-scheme: dark)");
		const follow = () => { if (!storedTheme()) applyTheme(systemTheme()); };
		if (query.addEventListener) query.addEventListener("change", follow);
		else if (query.addListener) query.addListener(follow);
	}

	function bindThemeToggle() {
		const btn = document.querySelector(".theme-toggle");
		if (!btn) return;
		applyTheme(document.documentElement.dataset.theme || systemTheme());
		btn.addEventListener("click", () => {
			const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
			applyTheme(next);
			try { localStorage.setItem("theme", next); } catch (e) { /* private mode */ }
		});
	}

	/* ----- Header: its height, and the menu on a narrow screen ----- */

	function bindHeader() {
		const header = document.querySelector(".site-header");
		if (!header) return;
		const root = document.documentElement;
		// A sticky bar of the page (the contents of the profile, the toolbar of
		// the publications) stands below the header and hides a target too.
		const bar = document.querySelector(".profile-toc, .pubs-toolbar");
		const measure = () => {
			root.style.setProperty("--header-h", Math.round(header.getBoundingClientRect().height) + "px");
			let extra = 0;
			if (bar && getComputedStyle(bar).position === "sticky") extra = Math.round(bar.getBoundingClientRect().height) + 8;
			root.style.setProperty("--sticky-extra", extra + "px");
		};
		measure();
		if (window.ResizeObserver) {
			const ro = new ResizeObserver(measure);
			ro.observe(header);
			if (bar) ro.observe(bar);
		}
		window.addEventListener("resize", measure);
		// The address named a section before the bars were measured: go there once more.
		if (location.hash.length > 1 && !document.getElementById("pubs-list")) {
			let target = null;
			try { target = document.getElementById(decodeURIComponent(location.hash.slice(1))); } catch (e) { /* a malformed anchor */ }
			if (target) requestAnimationFrame(() => target.scrollIntoView({ behavior: "instant", block: "start" }));
		}

		const nav = header.querySelector(".site-nav");
		if (!nav) return;
		const edges = () => {
			const max = nav.scrollWidth - nav.clientWidth;
			nav.classList.toggle("has-more-left", nav.scrollLeft > 4);
			nav.classList.toggle("has-more-right", nav.scrollLeft < max - 4);
		};
		const current = nav.querySelector('[aria-current="page"]');
		if (current && nav.scrollWidth > nav.clientWidth) {
			nav.scrollLeft = Math.max(0, current.offsetLeft - nav.offsetLeft - (nav.clientWidth - current.offsetWidth) / 2);
		}
		edges();
		nav.addEventListener("scroll", edges, { passive: true });
		window.addEventListener("resize", edges);
	}

	/* ----- Site-wide search ----- */

	function rootPrefix() {
		// JA/PL pages and other subdirs need "../" to reach the root.
		if (currentLang() !== "en") return "../";
		return inSubdir() ? "../" : "";
	}

	/* ----- The search rules of the publication list -----
	   publications.htm and the search overlay use the same rules, so the
	   overlay finds the entries that the list shows for the same words. */

	const PUB_TYPE_ORDER = ["book", "journal", "conference", "local", "talk", "patent", "dissertation", "other"];
	const PUB_TYPE_LABEL = {
		book: "Books & Chapters", journal: "Journals", conference: "International Conferences",
		local: "Local / Workshops", talk: "Talks & Lectures", patent: "Patents & Standards",
		dissertation: "Dissertations", other: "Other",
	};
	// An entry with a type that the list does not know is shown under "Other".
	const pubTypeOf = (p) => (PUB_TYPE_ORDER.includes(p && p.type) ? p.type : "other");

	// Texts are compared without capitals, diacritics and hyphens, so
	// "Ptaszyński" finds "Ptaszynski" and "low resource" finds "low-resource".
	const FOLD_PLAIN = { "ł": "l", "ø": "o", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i" };
	const FOLD_HYPHENS = /[\u002d\u00ad\u2010-\u2015\u2212]/g;
	function fold(s) {
		return String(s == null ? "" : s).toLowerCase()
			.replace(/[łøđßæœı]/g, (c) => FOLD_PLAIN[c])
			.normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
			.replace(FOLD_HYPHENS, "");
	}

	// A hyphen of the query divides two words: "low-resource" and "low resource"
	// find the same entries. The full-width hyphen of a Japanese keyboard
	// becomes a plain hyphen first.
	function queryTokens(q) {
		return fold(String(q == null ? "" : q).normalize("NFKD").replace(FOLD_HYPHENS, " ")).split(/\s+/).filter(Boolean);
	}

	// The text of an entry that the search reads: title, authors, venue, year,
	// notes, DOI and type.
	const PUB_HAY = new WeakMap();
	function pubHay(p) {
		let hay = PUB_HAY.get(p);
		if (hay == null) {
			const type = pubTypeOf(p);
			hay = fold([p.title, p.title_alt, p.authors, p.authors_alt, p.venue, p.year, p.note, p.doi,
				PUB_TYPE_LABEL[type], type].filter((v) => v != null).join(" "));
			PUB_HAY.set(p, hay);
		}
		return hay;
	}

	function pubMatches(p, q) {
		const tokens = Array.isArray(q) ? q : queryTokens(q);
		if (!tokens.length) return true;
		const hay = pubHay(p);
		return tokens.every((tok) => hay.includes(tok));
	}

	// Newer before older: by the year, then by the day or the month where the
	// entry states it, then by the place in the file.
	function pubsNewestFirst(list) {
		// A month without a day stands after the days of that month.
		const key = (p) => { const d = String(p.date || ""); return d.length === 7 ? d + "-00" : d; };
		return list.map((p, i) => [p, key(p), i]).sort((a, b) =>
			((b[0].year || 0) - (a[0].year || 0)) ||
			(a[1] === b[1] ? 0 : (a[1] < b[1] ? 1 : -1)) ||
			(a[2] - b[2])).map((x) => x[0]);
	}

	window.sitePubs = {
		TYPE_ORDER: PUB_TYPE_ORDER, TYPE_LABEL: PUB_TYPE_LABEL, typeOf: pubTypeOf,
		fold: fold, queryTokens: queryTokens, hay: pubHay, matches: pubMatches, newestFirst: pubsNewestFirst,
	};

	const SEARCH_PUBS_MAX = 8;
	let searchState = { index: null, pubs: null, loading: null, failed: false, results: [], cursor: 0, opener: null };

	// The overlay is a <dialog>: the browser keeps the focus inside it, makes
	// the page behind it inert, closes it with Escape and returns the focus.
	function renderSearchOverlay() {
		const s = t();
		const wrap = document.createElement("dialog");
		wrap.className = "site-search-overlay";
		wrap.setAttribute("aria-label", s.search);
		wrap.innerHTML = `
			<div class="site-search-overlay__backdrop" data-search-close></div>
			<div class="site-search-overlay__panel">
				<div class="site-search-overlay__inputrow">
					<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
						<circle cx="11" cy="11" r="7"/>
						<line x1="21" y1="21" x2="16.65" y2="16.65"/>
					</svg>
					<input type="search" class="site-search-overlay__input" placeholder="${escapeAttr(s.searchPlaceholder)}" aria-label="${escapeAttr(s.search)}" autocomplete="off">
					<button type="button" class="site-search-overlay__close" data-search-close aria-label="${escapeAttr(s.close)}">Esc</button>
				</div>
				<div class="site-search-overlay__results" aria-live="polite"></div>
				<div class="site-search-overlay__footer">${s.searchHint} · <kbd>↑</kbd> <kbd>↓</kbd> ${escHtml(s.searchNavigate)} · <kbd>↵</kbd> ${escHtml(s.searchOpen)}</div>
			</div>`;
		document.body.appendChild(wrap);
		return wrap;
	}

	// At the first opening the overlay loads the index of the pages and the
	// list of publications. Each one is used when it has arrived, and a file
	// that fails is asked for again at the next opening.
	function loadSearchIndex() {
		if (searchState.loading) return searchState.loading;
		const pages = (async () => {
			try {
				const r = await fetch(rootPrefix() + "assets/search-index.json", { cache: "no-cache" });
				if (!r.ok) throw new Error("HTTP " + r.status);
				const data = await r.json();
				searchState.index = (data.entries || []).map(e => ({
					...e,
					_title: fold(e.title),
					_hay: fold(e.title + " " + e.snippet + " " + (e.kind || "")),
				}));
				searchState.failed = false;
				return true;
			} catch (e) {
				console.warn("Search index load failed:", e);
				searchState.index = [];
				searchState.failed = true;
				return false;
			}
		})();
		const pubs = (async () => {
			try {
				const r = await fetch(rootPrefix() + "assets/publications.json", { cache: "no-cache" });
				if (!r.ok) throw new Error("HTTP " + r.status);
				const data = await r.json();
				searchState.pubs = pubsNewestFirst((data.publications || [])
					.filter((p) => p && typeof p === "object" && /^p\d{4}$/.test(p.id || "")));
				return true;
			} catch (e) {
				console.warn("Publication list load failed:", e);
				searchState.pubs = null;
				return false;
			}
		})();
		searchState.loading = Promise.all([pages, pubs]).then((ok) => {
			if (!ok[0] || !ok[1]) searchState.loading = null; // the next opening tries again
			return searchState.index;
		});
		return searchState.loading;
	}

	function searchQuery(q) {
		const toks = queryTokens(q);
		if (!toks.length || !searchState.index) return [];
		const scored = [];
		for (const entry of searchState.index) {
			let score = 0;
			for (const tok of toks) {
				if (!entry._hay.includes(tok)) { score = -1; break; }
				score += entry._title.includes(tok) ? 3 : 1;
			}
			if (score > 0) scored.push({ entry, score });
		}
		scored.sort((a, b) => b.score - a.score);
		return scored.slice(0, 24).map(x => x.entry);
	}

	// The publications that the words find, newest first, as rows of the overlay:
	// up to eight entries, and then one row that opens the whole list of matches.
	function searchPublications(q) {
		const s = t();
		const toks = queryTokens(q);
		if (!toks.length || !searchState.pubs) return [];
		const found = searchState.pubs.filter((p) => pubMatches(p, toks));
		if (!found.length) return [];
		const rows = found.slice(0, SEARCH_PUBS_MAX).map((p) => ({
			kind: p.year ? String(p.year) : "", pub: true,
			title: p.title || "",
			snippet: [p.authors, PUB_TYPE_LABEL[pubTypeOf(p)]].filter(Boolean).join(" · "),
			url: "publications.htm?id=" + p.id,
		}));
		rows.push({
			kind: "→", all: true,
			title: s.searchAllPubs.replace("{n}", found.length),
			snippet: "",
			url: "publications.htm?q=" + encodeURIComponent(String(q).trim()),
		});
		return rows;
	}

	function escHtml(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }

	// A result on a page that exists in the language of the visitor opens that version.
	function searchResultUrl(entry) {
		if (/^https?:\/\//.test(entry.url)) return entry.url;
		const file = entry.url.split(/[?#]/)[0];
		if (currentLang() !== "en" && TRANSLATED_PAGES.has(file)) return entry.url;
		return rootPrefix() + entry.url;
	}

	const jaText = (text) => (/[\u3040-\u30ff\u3400-\u9fff]/.test(String(text == null ? "" : text)) ? ' lang="ja"' : "");

	function renderSearchResults(overlay, query) {
		const s = t();
		const box = overlay.querySelector(".site-search-overlay__results");
		query = (query || "").trim();
		// The pages come first, then the publications.
		searchState.results = searchQuery(query).concat(searchPublications(query));
		searchState.cursor = 0;

		if (!query) {
			box.innerHTML = "";
			return;
		}

		// The index has not arrived yet: the list is drawn when it arrives.
		if (!searchState.index) {
			box.innerHTML = "";
			return;
		}

		if (!searchState.results.length) {
			// Without the list of publications, the row opens the search of the
			// publications page: the visitor may look for a paper.
			const url = "publications.htm?q=" + encodeURIComponent(query);
			const nothing = `<p class="site-search-overlay__empty">${escHtml(searchState.failed ? s.searchUnavailable : s.searchNothing)}</p>`;
			if (searchState.pubs) {
				box.innerHTML = nothing;
				return;
			}
			box.innerHTML = nothing +
				`<a class="site-search-overlay__result is-fallback is-active" href="${escapeAttr(rootPrefix() + url)}">` +
					`<span class="site-search-overlay__kind">→</span>` +
					`<span class="site-search-overlay__body">` +
						`<strong>${escHtml(s.searchInPubs)}: “${escHtml(query)}”</strong>` +
					`</span>` +
				`</a>`;
			searchState.results = [{ url, title: s.searchInPubs, snippet: query, kind: "fallback" }];
			return;
		}

		box.innerHTML = searchState.results.map((r, i) =>
			`<a class="site-search-overlay__result${i === 0 ? " is-active" : ""}${r.all ? " is-fallback" : ""}${r.pub ? " is-pub" : ""}" href="${escapeAttr(searchResultUrl(r))}" data-i="${i}">` +
				`<span class="site-search-overlay__kind">${escHtml(r.kind || "")}</span>` +
				`<span class="site-search-overlay__body">` +
					`<strong${r.pub ? jaText(r.title) : ""}>${escHtml(r.title)}</strong>` +
					(r.snippet ? `<span class="site-search-overlay__snippet"${r.pub ? jaText(r.snippet) : ""}>${escHtml(r.snippet)}</span>` : "") +
				`</span>` +
			`</a>`
		).join("");
	}

	function moveCursor(overlay, dir) {
		if (!searchState.results.length) return;
		searchState.cursor = (searchState.cursor + dir + searchState.results.length) % searchState.results.length;
		overlay.querySelectorAll(".site-search-overlay__result").forEach((el, i) => {
			el.classList.toggle("is-active", i === searchState.cursor);
			if (i === searchState.cursor) el.scrollIntoView({ block: "nearest" });
		});
	}

	function openSearch(overlay) {
		if (overlay.open) return;
		searchState.opener = document.activeElement;
		if (overlay.showModal) overlay.showModal(); else overlay.setAttribute("open", "");
		document.body.classList.add("has-search-open");
		const input = overlay.querySelector(".site-search-overlay__input");
		input.value = "";
		renderSearchResults(overlay, "");
		input.focus();
		// When the index arrives, the list is drawn for the text that the box has then.
		loadSearchIndex().then(() => { if (overlay.open) renderSearchResults(overlay, input.value); });
	}

	function closeSearch(overlay) {
		if (overlay.open) { if (overlay.close) overlay.close(); else overlay.removeAttribute("open"); }
	}

	function bindSearch() {
		const overlay = renderSearchOverlay();
		const input = overlay.querySelector(".site-search-overlay__input");

		// Header button
		document.querySelectorAll(".site-search-btn").forEach(b => {
			b.addEventListener("click", () => openSearch(overlay));
		});

		// Backdrop / Esc-button close
		overlay.querySelectorAll("[data-search-close]").forEach(el => {
			el.addEventListener("click", () => closeSearch(overlay));
		});

		// Every way of closing (button, backdrop, Escape, a chosen result) ends here.
		overlay.addEventListener("close", () => {
			document.body.classList.remove("has-search-open");
			const opener = searchState.opener;
			searchState.opener = null;
			if (opener && opener.focus && document.contains(opener)) opener.focus();
		});

		// Input
		let debounce;
		input.addEventListener("input", () => {
			clearTimeout(debounce);
			debounce = setTimeout(() => renderSearchResults(overlay, input.value), 90);
		});
		input.addEventListener("keydown", (e) => {
			if (e.key === "ArrowDown") { e.preventDefault(); moveCursor(overlay, +1); }
			else if (e.key === "ArrowUp") { e.preventDefault(); moveCursor(overlay, -1); }
			else if (e.key === "Enter") {
				e.preventDefault();
				// The list follows the box with a short delay: draw it for the present text first.
				clearTimeout(debounce);
				if (searchState.index) {
					const cursor = searchState.cursor;
					const before = searchState.results.map(r => r.url).join("\n");
					renderSearchResults(overlay, input.value);
					if (searchState.results.map(r => r.url).join("\n") === before) searchState.cursor = cursor;
				}
				const r = searchState.results[searchState.cursor];
				if (r) {
					// A result on the page that is open: the overlay closes, and the page moves to the section.
					closeSearch(overlay);
					window.location.href = searchResultUrl(r);
				}
			}
		});

		// A click on a result: the overlay closes also when the result is on this page.
		overlay.querySelector(".site-search-overlay__results").addEventListener("click", (e) => {
			if (e.target.closest && e.target.closest("a.site-search-overlay__result")) closeSearch(overlay);
		});

		// Global hotkeys: "/" and Ctrl/Cmd+K open (when not in an input). Escape closes through the <dialog>.
		document.addEventListener("keydown", (e) => {
			if (overlay.open) return;
			const inEditable = e.target && (
				/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) ||
				e.target.isContentEditable
			);
			if (e.key === "/" && !inEditable && !e.metaKey && !e.ctrlKey && !e.altKey) {
				e.preventDefault(); openSearch(overlay);
			}
			if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) {
				e.preventDefault(); openSearch(overlay);
			}
		});
	}

	/* ----- Slot injection ----- */

	function injectSlot(name, html) {
		document.querySelectorAll(`[data-include="${name}"]`).forEach(el => {
			el.outerHTML = html;
		});
	}

	/* ----- Rotating portrait (Home hero + Profile photo) -----
	   Reproduces the original site's effect: the canonical portrait
	   alternates with candid / generated photos every few seconds,
	   here with a gentle cross-fade. A button beside the portrait pauses
	   the change. With the system setting "reduce motion" the portrait
	   starts paused. The frames are small copies in images/portrait/
	   (the full-size files stay in images/), and each frame is loaded
	   shortly before it is shown. */

	const ROTATION_FRAMES = [
		"IMG_2645", "IMG_2646", "IMG_2647", "IMG_2648", "IMG_2649", "IMG_2650",
		"stablediffusion01", "stablediffusion02", "stablediffusion03", "stablediffusion04",
	];
	const ROTATION_MS = 3600;

	function bindPortraitRotator() {
		const targets = document.querySelectorAll(".hero__portrait img, .profile-meta img");
		if (!targets.length) return;
		const s = t();
		const reduced = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

		targets.forEach(img => {
			const src0 = img.getAttribute("src") || "";
			const slash = src0.lastIndexOf("/");
			const dir = slash >= 0 ? src0.slice(0, slash + 1) : "";
			// The portrait itself, then one frame, then the portrait again, and so on.
			const urls = [];
			ROTATION_FRAMES.forEach(f => { urls.push(src0); urls.push(dir + "portrait/" + f + ".webp"); });

			const wrap = document.createElement("span");
			wrap.className = "portrait-wrap";
			img.parentNode.insertBefore(wrap, img);
			wrap.appendChild(img);
			const btn = document.createElement("button");
			btn.type = "button";
			btn.className = "portrait-pause";
			btn.innerHTML =
				'<svg class="icon-pause" viewBox="0 0 12 12" aria-hidden="true"><rect x="2" y="1.5" width="3" height="9" fill="currentColor"/><rect x="7" y="1.5" width="3" height="9" fill="currentColor"/></svg>' +
				'<svg class="icon-play" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.5v9l7-4.5z" fill="currentColor"/></svg>';
			wrap.appendChild(btn);

			// Keep any existing transform transition (hero hover-scale).
			img.style.transition = "opacity .6s ease, transform .3s ease";

			let idx = 0;
			let timer = 0;
			let paused = reduced;
			const preload = (i) => { const next = new Image(); next.src = urls[i % urls.length]; };
			const step = () => {
				idx = (idx + 1) % urls.length;
				const next = urls[idx];
				img.style.opacity = "0";
				setTimeout(() => {
					img.src = next;
					requestAnimationFrame(() => { img.style.opacity = "1"; });
					preload(idx + 1);
				}, 600);
			};
			const run = () => {
				clearInterval(timer);
				timer = 0;
				if (!paused && !document.hidden) {
					preload(idx + 1);
					timer = setInterval(step, ROTATION_MS);
				}
			};
			const show = () => {
				btn.setAttribute("aria-pressed", paused ? "true" : "false");
				const label = paused ? s.portraitPlay : s.portraitPause;
				btn.setAttribute("aria-label", label);
				btn.setAttribute("title", label);
			};
			btn.addEventListener("click", () => { paused = !paused; show(); run(); });
			// A tab in the background does not change the portrait.
			document.addEventListener("visibilitychange", run);
			show();
			run();
		});
	}

	/* ----- Profile TOC compact-on-scroll ----- */

	function bindProfileToc() {
		const toc = document.querySelector(".profile-toc");
		if (!toc) return;
		const onScroll = () => {
			toc.classList.toggle("is-compact", window.scrollY > 150);
		};
		window.addEventListener("scroll", onScroll, { passive: true });
		onScroll();
	}

	// ---- Link check ---------------------------------------------
	// A workflow checks the external addresses once a month and writes a
	// summary to the branch "reports". The block <p id="link-check"> shows the
	// date of the last complete check. Every value of the summary is written
	// into the page as text.
	const LINK_CHECK_SUMMARY = "https://raw.githubusercontent.com/ptaszynski/ptaszynski.github.io/reports/link-check.json";
	const DATE_LOCALE = { en: "en-GB", ja: "ja-JP", pl: "pl-PL" };

	// "2026-12-25" becomes a date in the language of the page. Any other value gives "".
	function linkCheckDate(value) {
		const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(typeof value === "string" ? value : "");
		if (!m) return "";
		const date = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
		if (isNaN(date) || date.getUTCFullYear() !== +m[1] || date.getUTCMonth() !== +m[2] - 1 || date.getUTCDate() !== +m[3]) return "";
		try {
			return date.toLocaleDateString(DATE_LOCALE[currentLang()],
				{ year: "numeric", month: "long", day: "numeric", timeZone: "UTC" });
		} catch (_) { return m[0]; }
	}

	async function bindLinkCheck() {
		const block = document.getElementById("link-check");
		if (!block) return;
		const s = t();
		const write = (name, text) => {
			const node = block.querySelector(`[data-link-check="${name}"]`);
			if (node) node.textContent = text;
		};
		write("date", s.linksMonthly);
		write("report", s.linksReport);
		write("history", s.linksHistory);
		try {
			const r = await fetch(LINK_CHECK_SUMMARY);
			if (!r.ok) return;
			const summary = await r.json();
			if (!summary || summary.complete !== true) return;
			const date = linkCheckDate(summary.checked);
			if (date) write("date", s.linksChecked.replace("{date}", date));
		} catch (_) { /* Without the summary, the block keeps its general sentence and its two links. */ }
	}

	/* ----- News of the home pages -----
	   The items are in assets/news.json. scripts/build_news.py writes the same
	   list into the three home pages, so the page is complete without this
	   script. With it, an edit of news.json shows at once. */
	const NEWS_MONTHS = {
		en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
		pl: ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień",
			"wrzesień", "październik", "listopad", "grudzień"]
	};

	function newsDateLabel(date, lang) {
		const m = /^(\d{4})(?:-(\d{2}))?$/.exec(date);
		if (!m) return "";
		const month = m[2] ? +m[2] : 0;
		if (month > 12) return "";
		if (lang === "ja") return month ? `${m[1]}年${month}月` : `${m[1]}年`;
		return month ? `${NEWS_MONTHS[lang][month - 1]} ${m[1]}` : m[1];
	}

	async function bindNews() {
		const list = document.querySelector("ul.news-list");
		if (!list) return;
		const lang = currentLang();
		try {
			const r = await fetch(rootPrefix() + "assets/news.json", { cache: "no-cache" });
			if (!r.ok) return;
			const items = (await r.json()).items;
			if (!Array.isArray(items) || !items.length) return;
			const rows = [];
			for (const item of items) {
				const label = newsDateLabel(String(item.date || ""), lang);
				if (!/^[a-z0-9-]+$/.test(item.id || "") || !label || !item[lang]) return;
				rows.push(`<li id="news-${item.id}"><time datetime="${item.date}">${label}</time><p>${item[lang]}</p></li>`);
			}
			list.innerHTML = rows.join("");
			// The list was rebuilt, so go to the item that the address names.
			if (location.hash.startsWith("#news-")) {
				const target = document.getElementById(location.hash.slice(1));
				if (target) target.scrollIntoView();
			}
		} catch (_) { /* Without the file, the list written into the page stays. */ }
	}

	/* ----- Research pages: the link from a citation to its entry -----
	   Each citation with a data-pub attribute gets a link to its entry in the
	   publication list (publications.htm?id=...). */
	function bindCiteLinks() {
		const s = t();
		document.querySelectorAll(".project__cites li[data-pub]").forEach(li => {
			const id = li.getAttribute("data-pub");
			if (!/^p\d{4}$/.test(id)) return;
			const a = document.createElement("a");
			a.href = rootPrefix() + "publications.htm?id=" + id;
			a.className = "cite-link";
			a.textContent = s.citeLink;
			a.title = s.citeTitle;
			li.appendChild(document.createTextNode(" "));
			li.appendChild(a);
		});
	}

	/* ----- Ko-fi button -----
	   The pages queue the call of the Ko-fi widget (window.kofiQueue). The
	   script of Ko-fi is loaded here, after the page, so it cannot hold the
	   page back. The widget writes its button with document.write, which
	   would replace a finished page, so the text is caught and put into the
	   slot. When the script is blocked, the plain link of the page stays and
	   no error is raised. */
	const KOFI_WIDGET = "https://storage.ko-fi.com/cdn/widget/Widget_2.js";

	function bindKofi() {
		const queue = window.kofiQueue;
		const slots = document.querySelectorAll("[data-kofi]");
		if (!Array.isArray(queue) || !queue.length || !slots.length) return;
		const script = document.createElement("script");
		script.src = KOFI_WIDGET;
		script.async = true;
		script.onerror = () => { /* blocked or offline: the plain link stays */ };
		script.onload = () => {
			const write = document.write, writeln = document.writeln;
			slots.forEach((slot, i) => {
				const draw = queue[i] || queue[0];
				let html = "";
				try {
					document.write = document.writeln = (...parts) => { html += parts.join(""); };
					draw();
				} catch (e) {
					html = "";
				} finally {
					document.write = write;
					document.writeln = writeln;
				}
				if (/kofi-button/.test(html)) slot.innerHTML = html;
			});
		};
		document.head.appendChild(script);
	}

	function init() {
		injectSlot("header", renderHeader());
		injectSlot("footer", renderFooter());
		// On a page with <base> (404.html), "#main" would lead to the home page.
		if (document.querySelector("base[href]")) {
			const skip = document.querySelector("a.skip-link");
			if (skip) skip.setAttribute("href", location.pathname + location.search + "#main");
		}
		bindThemeToggle();
		bindHeader();
		bindSearch();
		bindCiteLinks();
		bindKofi();
		bindProfileToc();
		bindPortraitRotator();
		bindLinkCheck();
		bindNews();
		bindCounterNote();
		countPageView();
	}

	initTheme(); // the <head> of the page has set the palette already; this call also follows a change of the system
	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", init);
	} else {
		init();
	}
})();

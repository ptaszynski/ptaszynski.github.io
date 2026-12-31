#!/usr/bin/env node
/* Builds the BibTeX record of every entry of assets/publications.json with
   assets/bibtex.js, the code of the BibTeX cards on publications.htm, and
   tests the records. Node without packages.

   node scripts/bibtex_check.js                 test all records
   node scripts/bibtex_check.js --dump FILE     also write all records to FILE
   node scripts/bibtex_check.js --show p0102    print the record of one entry
   node scripts/bibtex_check.js --root FOLDER   check the site in FOLDER

   The result is 0 when every test passes, and 1 otherwise. See scripts/README.md. */

"use strict";

const fs = require("fs");
const path = require("path");

const args = process.argv.slice(2);
function option(name) {
	const i = args.indexOf(name);
	return i >= 0 ? args[i + 1] : null;
}
const root = path.resolve(option("--root") || path.join(__dirname, ".."));
const Bib = require(path.join(root, "assets", "bibtex.js"));
const data = JSON.parse(fs.readFileSync(path.join(root, "assets", "publications.json"), "utf8"));
const pubs = data.publications || [];

const REQUIRED = {
	article: ["author", "title", "journal", "year"],
	inproceedings: ["author", "title", "booktitle", "year"],
	incollection: ["author", "title", "booktitle", "year"],
	book: ["title", "publisher", "year"],
	proceedings: ["editor", "title", "year"],
	phdthesis: ["author", "title", "school", "year"],
	mastersthesis: ["author", "title", "school", "year"],
	misc: ["title", "year"],
};
const MONTHS = new Set(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]);

// Reads one record into { type, key, fields: {name: {value, braced}}, error }.
function parseRecord(text) {
	const head = /^@(\w+)\s*\{\s*([^,\s]*)\s*,/.exec(text);
	if (!head) return { error: "the record does not start with @type{key," };
	const out = { type: head[1].toLowerCase(), key: head[2], fields: {}, order: [] };
	let i = head[0].length;
	const n = text.length;
	const space = () => { while (i < n && /\s/.test(text[i])) i++; };
	for (;;) {
		space();
		if (text[i] === "}") { i++; break; }
		const name = /^[A-Za-z][\w-]*/.exec(text.slice(i));
		if (!name) return Object.assign(out, { error: "a field name was expected at position " + i });
		i += name[0].length;
		space();
		if (text[i] !== "=") return Object.assign(out, { error: "'=' is missing after " + name[0] });
		i++;
		space();
		let value = "", braced = false;
		if (text[i] === "{") {
			braced = true;
			let depth = 0;
			const start = i + 1;
			for (; i < n; i++) {
				if (text[i] === "\\") { i++; continue; }
				if (text[i] === "{") depth++;
				else if (text[i] === "}") { depth--; if (!depth) break; }
			}
			if (i >= n) return Object.assign(out, { error: "the braces of " + name[0] + " are not closed" });
			value = text.slice(start, i);
			i++;
		} else {
			const bare = /^[A-Za-z0-9]+/.exec(text.slice(i));
			if (!bare) return Object.assign(out, { error: "the value of " + name[0] + " is missing" });
			value = bare[0];
			i += bare[0].length;
		}
		const field = name[0].toLowerCase();
		if (out.fields[field]) return Object.assign(out, { error: "the field " + field + " occurs twice" });
		out.fields[field] = { value: value, braced: braced };
		out.order.push(field);
		space();
		if (text[i] === ",") { i++; continue; }
		space();
		if (text[i] === "}") { i++; break; }
		return Object.assign(out, { error: "',' or '}' was expected after " + field });
	}
	if (text.slice(i).trim()) return Object.assign(out, { error: "text follows the end of the record" });
	return out;
}

// Braces of a value are balanced and never close below the start.
function balanced(value) {
	let depth = 0;
	for (let i = 0; i < value.length; i++) {
		if (value[i] === "\\") { i++; continue; }
		if (value[i] === "{") depth++;
		else if (value[i] === "}" && --depth < 0) return false;
	}
	return depth === 0;
}

const LEAK = [
	[/\|\|/, "'||'"],
	[/Impact factor/i, "an impact factor"],
	[/<\/?[a-z][^>]*>/i, "an HTML tag"],
	[/\bundefined\b|\bNaN\b|\[object /, "a value of the program"],
	[/\((?:PDF|pdf)\b|\b\d+(?:\.\d+)?\s?(?:MB|kB|KB)\b/, "a file size"],
	[/\bBuy at\b|\bAvailable at\b/i, "a shop sentence"],
	[/\(to appear\)/i, "'(to appear)'"],
];

// A key is the id of the entry, or the family name of the first author, the
// year and one word (or the id), with "-2", "-3" for a repeated key.
const KEY_FORM = /^[A-Z][A-Za-z]*(?:19|20)\d{2}(?:[A-Z][A-Za-z0-9]*|p\d{4})(?:-\d+)?$/;

// The names of one author field, and the text of a name outside its braces.
function namesOf(value) { return value.split(/\s+and\s+/); }
function unbraced(name) {
	let out = "", depth = 0;
	for (let i = 0; i < name.length; i++) {
		if (name[i] === "\\") { if (!depth) out += name[i] + (name[i + 1] || ""); i++; continue; }
		if (name[i] === "{") depth++;
		else if (name[i] === "}") depth--;
		else if (!depth) out += name[i];
	}
	return out;
}
// "Chang, Zi Shen" and "Zi Shen Chang" are one person with one family name.
function familyOf(name) {
	const plain = unbraced(name).trim();
	if (!plain) return "";
	return plain.indexOf(",") >= 0 ? plain.split(",")[0].trim() : plain.split(/\s+/).pop();
}
// The words of a name without capitals and diacritics, so "Rzepka Rafał" and
// "Rafal Rzepka" are compared.
function wordsOf(name) {
	return (Bib.ascii(unbraced(name)).toLowerCase().match(/[^\s,.\-]+/g) || []).sort().join(" ");
}
// An address is a list of places. The words that are no part of a place
// (a hall, a host, a part of an event, the form of an event) are the words
// of assets/bibtex.js, so the two files cannot differ.
function notAPlace(address) {
	return address.replace(/[{}\\]/g, "").split(/\s*[,，、]\s*/).some((part) => Bib.notAnAddress(part));
}

const built = Bib.build(pubs);
const problems = [];
const seen = new Map();
const types = {};
const families = new Map();   // the words of a name -> its family name and the first entry with it
let explicit = 0;

pubs.forEach((p) => {
	const id = p.id;
	const text = built.records[id];
	const say = (msg) => problems.push(id + ": " + msg);
	if (!text) { say("no record"); return; }
	if (p.bibtex) explicit++;
	const r = parseRecord(text);
	if (r.error) { say(r.error); return; }
	types[r.type] = (types[r.type] || 0) + 1;

	if (!r.key) say("empty key");
	else if (!/^[A-Za-z0-9][A-Za-z0-9:_.\-]*$/.test(r.key)) say("the key " + r.key + " has a character outside A-Z, a-z, 0-9, : _ . -");
	if (r.key !== built.keys[id]) say("the key of the record (" + r.key + ") differs from the key list (" + built.keys[id] + ")");
	if (/^anon/i.test(r.key)) say("the key " + r.key + " has no family name");
	else if (r.key !== id && !KEY_FORM.test(r.key)) say("the key " + r.key + " does not have the form Family + year + word");
	const keyYear = r.key !== id && /(?:19|20)\d{2}/.exec(r.key);
	if (keyYear && p.year && keyYear[0] !== String(p.year)) say("the key " + r.key + " has another year than the entry (" + p.year + ")");
	if (seen.has(r.key)) say("the key " + r.key + " is also the key of " + seen.get(r.key));
	else seen.set(r.key, id);

	const required = REQUIRED[r.type];
	if (!required) say("unknown record type @" + r.type);
	(required || []).forEach((f) => { if (!r.fields[f]) say("@" + r.type + " without the field " + f); });
	if (r.type === "book" && !r.fields.author && !r.fields.editor) say("@book without author and editor");
	if (r.type === "misc" && !r.fields.howpublished && !r.fields.note) say("@misc without howpublished and note");

	Object.keys(r.fields).forEach((f) => {
		const v = r.fields[f].value;
		if (!v.trim()) { say("the field " + f + " is empty"); return; }
		if (v !== v.trim() || /\s{2,}|[\n\t]/.test(v)) say("the field " + f + " has stray white space");
		if (!balanced(v)) say("the braces of the field " + f + " are not balanced");
		if (f === "month") {
			if (r.fields[f].braced || !MONTHS.has(v)) say("month must be one of jan to dec without braces, found " + v);
			return;
		}
		if (!r.fields[f].braced) say("the field " + f + " has no braces");
		if (f === "url" || f === "doi") {
			if (/[\\\s]/.test(v)) say("the field " + f + " contains a backslash or white space: " + v);
			if (f === "url" && !/^https?:\/\/[^\s/]+(\/|$)/.test(v)) say("url is not an absolute address: " + v);
			if (f === "doi" && !/^10\.\d{4,9}\/\S+$/.test(v)) say("doi does not have the form 10.xxxx/...: " + v);
			return;
		}
		LEAK.forEach(([re, what]) => { if (re.test(v)) say("the field " + f + " contains " + what + ": " + v.slice(0, 80)); });
		if (/(^|[^\\])[%#&$_^~]/.test(v)) say("the field " + f + " has a special character without a backslash: " + v.slice(0, 80));
		if (f === "year" && !/^(19|20)\d{2}$/.test(v)) say("year is not a year: " + v);
		if (f === "volume" && !/^[A-Z]?\d+(-[A-Z0-9]+)*$/.test(v)) say("volume has an unknown form: " + v);
		if (f === "number" && !/^\d+([-/]\d+)?(, Part [A-Z])?$/.test(v) && r.type !== "misc") say("number is not a number: " + v);
		if (f === "pages" && !/^[A-Za-z]?\d+(--[A-Za-z]?\d+)?$/.test(v)) say("pages have an unknown form: " + v);
		if (f === "numpages" && !/^\d+$/.test(v)) say("numpages is not a number: " + v);
		if (f === "isbn" && !/^[\dXx-]{10,17}$/.test(v)) say("isbn has an unknown form: " + v);
		if ((f === "author" || f === "editor") && /[,，、]\s*$|^\s*and\b|\band\s*$|\(|（/.test(v)) say("the field " + f + " has a stray separator or bracket: " + v.slice(0, 80));
		if ((f === "journal" || f === "booktitle") && /^(?:In:?|Chapter in|Book Chapter in)\s/i.test(v)) say("the field " + f + " starts with a lead-in word: " + v.slice(0, 80));
		if (f === "address" && notAPlace(v)) say("address is not a place: " + v);
		if (f === "author" || f === "editor") {
			if (/;|\bet al\b/i.test(v)) say("the field " + f + " has ';' or 'et al': " + v.slice(0, 80));
			namesOf(v).forEach((name) => {
				const plain = unbraced(name);
				if (!name.trim()) { say("the field " + f + " has an empty name"); return; }
				// The whole name, also a name that stands in braces.
				const whole = name.replace(/[{}]/g, "").trim();
				if (!/\p{L}/u.test(whole) || /^(?:and|&)$/i.test(whole)) { say("the field " + f + " has a name without letters or the word 'and' as a name"); return; }
				if ((plain.match(/,/g) || []).length > 1) say("the name '" + name + "' has more than one comma");
				// A word in capitals is a family name that the generator did not read. A name
				// in double braces is the name of an organisation, and "III" is no family name.
				const corporate = /^\{\{[^{}]*\}\}$/.test(name.trim());
				if (!corporate && /(?:^|[^\p{L}])\p{Lu}{2,}(?![\p{L}])/u.test(whole.replace(/(?:^|\s)(?:II|III|IV)(?=[\s,]|$)/g, " "))) say("the name '" + name + "' has a word in capitals");
				if (p.bibtex) return;
				const family = Bib.ascii(familyOf(name));
				const words = wordsOf(name);
				if (!family || !words) return;
				const known = families.get(words);
				if (!known) families.set(words, { family: family, id: id });
				else if (known.family !== family) say("the name '" + name + "' has the family name " + family + ", and " + known.id + " has " + known.family + " for the same words");
			});
		}
	});

	// The record names as many authors as the entry. This also finds two
	// persons that a record written by hand divides by a comma, which BibTeX
	// reads as one name ("Michal Ptaszynski, Fumito Masui").
	{
		const listed = Bib.splitAuthors(p.authors);
		const field = r.fields[listed.role === "editors" ? "editor" : "author"];
		const count = field ? namesOf(field.value).length : 0;
		if (count !== listed.names.length) say("the record has " + count + " name(s) and the entry has " + listed.names.length);
	}

	if (p.doi && (!r.fields.doi || r.fields.doi.value !== p.doi)) say("the doi of the entry is not the doi of the record");
	if (p.bibtex) {
		// A record written by hand must follow the entry when the entry changes.
		const bare = (v) => String(v || "").replace(/[{}\\]/g, "").replace(/\s+/g, " ").trim();
		if (!r.fields.year || r.fields.year.value !== String(p.year)) say("the year of the record written by hand is not the year of the entry");
		if (!r.fields.title || bare(r.fields.title.value) !== bare(p.title)) say("the title of the record written by hand is not the title of the entry");
	}
	if (r.fields.doi && !p.doi) say("the record has a doi and the entry has none");
	if (p.note && (!r.fields.note || r.fields.note.value.indexOf(Bib.texEscape(p.note)) < 0)) say("the note of the entry is missing in the record");
});

const dump = option("--dump");
if (dump) {
	const lines = pubs.map((p) => "% " + p.id + " (" + p.type + ")\n" + built.records[p.id]);
	fs.writeFileSync(dump, lines.join("\n\n") + "\n", "utf8");
}
// The file of the button "Download .bib": the whole list, and one part of it.
[pubs, pubs.filter((p) => p.type === "journal")].forEach((part) => {
	const text = Bib.file(part, built, { filter: "test", date: "2000-01-01" });
	const count = (text.match(/^@\w+\{/gm) || []).length;
	if (count !== part.length) problems.push("the .bib file of " + part.length + " entries has " + count + " records");
	if (!text.startsWith("% ") || text.charCodeAt(0) === 0xFEFF) problems.push("the .bib file does not begin with a comment line");
	if (text.indexOf("% Entries: " + part.length + "\n") < 0) problems.push("the .bib file does not state its number of entries");
	if (/undefined|\[object /.test(text)) problems.push("the .bib file contains a value that is no text");
	if (!text.endsWith("}\n")) problems.push("the .bib file does not end with a record and a line break");
});
const show = option("--show");
if (show) {
	console.log(built.records[show] || "No entry with the id " + show);
	process.exit(built.records[show] ? 0 : 1);
}

console.log("BibTeX records: " + pubs.length + " entries, " + seen.size + " different keys, " + explicit + " records written by hand");
console.log("Record types: " + Object.keys(types).sort().map((t) => t + " " + types[t]).join(", "));
const idKeys = pubs.filter((p) => built.keys[p.id] === p.id).map((p) => p.id);
console.log("Entries with their id as key (first author in Japanese script without a reading in KEY_FAMILY, or no author): " + idKeys.length +
	(idKeys.length ? " (" + idKeys.join(", ") + ")" : ""));
if (problems.length) {
	console.log("");
	problems.forEach((line) => console.log("  - " + line));
	console.log("\nRESULT: FAIL (" + problems.length + " problem(s))");
	process.exit(1);
}
console.log("RESULT: pass");

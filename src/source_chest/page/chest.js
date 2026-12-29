/* source-chest: the page. It unlocks the chest when it is locked, opens the item the address's fragment names
   (#claim=…, #statement=…, #document=…, with &snapshot=…), and shows its sources: the text with the excerpt
   highlighted, and the original beside it with its approximate span. README, "The page" and "Links". */
(function () {
	"use strict";

	var KINDS = ["claim", "statement", "document"];
	var IDENTITY = /^(.+_\d{8}T\d{6}Z)(?:_r(\d+))?$/;
	var MESSAGES = {
		revision: "This link was made from another revision of the same snapshot. Ids name the same items across revisions, but a corrective revision may have changed this one.",
		other: "This link was made from another snapshot. Ids mean nothing across snapshots: this id may name another item than the one the link meant.",
		unchecked: "This link doesn't say which snapshot it was made from, so it couldn't be checked."
	};
	var STATUS = {
		"set-aside": "This statement is in no claim: claim inference set it aside.",
		"claim-rejected": "This statement is in no claim: its claim was left out of the bundle."
	};

	var $ = function (id) { return document.getElementById(id); };
	var meta = JSON.parse($("chest-meta").textContent);
	var chest = null;
	var index = null;
	var confirmed = {};

	/* DOM ------------------------------------------------------------------------------------------------- */

	function el(tag, attrs) {
		var e = document.createElement(tag);
		Object.keys(attrs || {}).forEach(function (k) {
			var v = attrs[k];
			if (v === null || v === undefined || v === false) return;
			if (k === "class") e.className = v;
			else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), v);
			else e.setAttribute(k, v === true ? "" : v);
		});
		for (var i = 2; i < arguments.length; i++) append(e, arguments[i]);
		return e;
	}
	function append(e, child) {
		if (child === null || child === undefined || child === false) return;
		if (Array.isArray(child)) { child.forEach(function (c) { append(e, c); }); return; }
		e.append(child instanceof Node ? child : String(child));
	}

	/* Data ------------------------------------------------------------------------------------------------ */

	function bytes(b64) {
		var bin = atob(b64.trim());
		var out = new Uint8Array(bin.length);
		for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
		return out;
	}

	function gunzip(data) {
		var stream = new Blob([data]).stream().pipeThrough(new DecompressionStream("gzip"));
		return new Response(stream).text().then(JSON.parse);
	}

	function decrypt(data, password) {
		var lock = meta.lock;
		var subtle = window.crypto && window.crypto.subtle;
		if (!subtle) return Promise.reject(new Error("insecure"));
		return subtle.importKey("raw", new TextEncoder().encode(password.normalize("NFC")), "PBKDF2", false, ["deriveKey"])
			.then(function (base) {
				return subtle.deriveKey({ name: "PBKDF2", salt: bytes(lock.salt), iterations: lock.iterations, hash: "SHA-256" },
					base, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
			})
			.then(function (key) { return subtle.decrypt({ name: "AES-GCM", iv: bytes(lock.nonce) }, key, data); })
			.then(function (plain) { return new Uint8Array(plain); });
	}

	function open(data) {
		chest = data;
		index = { claim: {}, statement: {}, document: {}, actor: {}, byClaim: {}, byDocument: {} };
		chest.claims.forEach(function (c) { index.claim[c.id] = c; });
		chest.actors.forEach(function (a) { index.actor[a.id] = a; });
		chest.documents.forEach(function (d) { index.document[d.id] = d; });
		chest.statements.forEach(function (s) {
			index.statement[s.id] = s;
			if (s.claim_id) (index.byClaim[s.claim_id] = index.byClaim[s.claim_id] || []).push(s);
			(index.byDocument[s.source_document_id] = index.byDocument[s.source_document_id] || []).push(s);
		});
		$("lock").hidden = true;
		$("entry").hidden = false;
		document.body.dataset.state = "open";
		window.addEventListener("hashchange", route);
		route();
	}

	function has(kind, id) { return Object.prototype.hasOwnProperty.call(index[kind], id); }

	/* Offsets: the chest's are code points, JavaScript's strings count UTF-16 units. */
	function units(text, codePoints) {
		var unit = 0;
		for (var n = 0; n < codePoints && unit < text.length; n++) {
			var c = text.charCodeAt(unit);
			unit += (c >= 0xd800 && c <= 0xdbff && unit + 1 < text.length) ? 2 : 1;
		}
		return unit;
	}

	/* Links ----------------------------------------------------------------------------------------------- */

	function encode(value) {
		return encodeURIComponent(value).replace(/[!'()*]/g, function (c) {
			return "%" + c.charCodeAt(0).toString(16).toUpperCase();
		});
	}
	function fragment(kind, id) { return "#" + kind + "=" + encode(id) + "&snapshot=" + encode(chest.identity.snapshot); }
	function chestLink(kind, id) { return location.href.split("#")[0] + fragment(kind, id); }

	function parse(hash) {
		var out = {};
		hash.replace(/^#/, "").split("&").forEach(function (part) {
			if (!part) return;
			var i = part.indexOf("=");
			var k = i < 0 ? part : part.slice(0, i), v = i < 0 ? "" : part.slice(i + 1);
			try { out[decodeURIComponent(k)] = decodeURIComponent(v); } catch (e) { out[k] = v; }
		});
		return out;
	}

	function check(given, own) {
		if (!given) return "unchecked";
		if (given === own) return "same";
		var a = IDENTITY.exec(given), b = IDENTITY.exec(own);
		return a && b && a[1] === b[1] ? "revision" : "other";
	}

	function go(kind, id) {
		var hash = fragment(kind, id);
		if (location.hash === hash) route(); else location.hash = hash;
	}

	/* Routing --------------------------------------------------------------------------------------------- */

	function banner(level, text, action) {
		$("banner").replaceChildren(el("div", { class: "banner " + level, role: level === "warning" ? "alert" : "status" }, text, action));
	}

	function route() {
		var f = parse(location.hash);
		var kind = KINDS.filter(function (k) { return Object.prototype.hasOwnProperty.call(f, k); })[0];
		$("banner").replaceChildren();
		if (!kind) return home();
		var id = f[kind];
		var state = check(f.snapshot, chest.identity.snapshot);
		if (state === "other" && !confirmed[location.hash]) {
			var hash = location.hash;
			banner("warning", MESSAGES.other + " This chest is " + chest.identity.snapshot + "; the link names " + f.snapshot + ".",
				el("button", { type: "button", onclick: function () { confirmed[hash] = true; route(); } }, "Show it anyway"));
			$("view").replaceChildren();
			return;
		}
		if (state !== "same") banner(state === "other" ? "warning" : "note", MESSAGES[state]);
		if (kind === "claim") claimView(id, null);
		else if (kind === "statement") statementView(id);
		else documentView(id);
		window.scrollTo(0, 0);
	}

	function entry(event) {
		event.preventDefault();
		var value = $("entry-input").value.trim();
		if (!value) return;
		var hashAt = value.indexOf("#");
		if (hashAt >= 0) {
			var hash = value.slice(hashAt);
			if (location.hash === hash) route(); else location.hash = hash;
			return;
		}
		var kinds = KINDS.filter(function (k) { return has(k, value); });
		if (kinds.length === 1) return go(kinds[0], value);
		$("banner").replaceChildren();
		if (!kinds.length) {
			$("view").replaceChildren(el("p", { class: "message" }, "No claim, statement or document has the id “" + value + "” in this chest."));
			return;
		}
		$("view").replaceChildren(
			el("p", {}, "The id “" + value + "” names several items:"),
			el("ul", { class: "choices" }, kinds.map(function (k) {
				return el("li", {}, el("button", { type: "button", onclick: function () { go(k, value); } }, "Open the " + k));
			})));
	}

	/* Views ----------------------------------------------------------------------------------------------- */

	function home() {
		$("view").replaceChildren(
			el("h1", {}, chest.identity.title || chest.identity.slug),
			el("p", {}, "Open a claim, a statement or a document by its id, or paste a chest link, in the box at the top."),
			el("p", { class: "meta" },
				el("span", {}, chest.claims.length + " claims"),
				el("span", {}, chest.statements.length + " statements"),
				el("span", {}, chest.documents.length + " documents")),
			chest.descriptions.corpus ? el("p", {}, chest.descriptions.corpus) : null);
	}

	function notFound(kind, id) {
		$("view").replaceChildren(el("p", { class: "message" }, "No " + kind + " has the id “" + id + "” in this chest."
			+ (kind === "document" ? " A chest holds only the documents with statements." : "")));
	}

	function documentLine(d) {
		return el("span", { class: "meta" }, [d.outlet, d.title, d.published_at].filter(Boolean).map(function (x) { return el("span", {}, x); }));
	}

	function claimView(id, selectedId) {
		var claim = index.claim[id];
		if (!has("claim", id)) return notFound("claim", id);
		var actor = index.actor[claim.actor_id] || {};
		var statements = index.byClaim[id] || [];
		var documents = {};
		statements.forEach(function (s) { documents[s.source_document_id] = true; });
		var sources = el("div", { id: "sources" });
		var items = statements.map(function (s) {
			var d = index.document[s.source_document_id] || {};
			return el("li", { "data-id": s.id, onclick: function () { select(s, true); } },
				el("div", {}, s.text), documentLine(d));
		});
		function select(s, scroll) {
			items.forEach(function (li) { li.classList.toggle("selected", li.dataset.id === s.id); });
			sources.replaceChildren(statementBox(s), documentView.render(index.document[s.source_document_id], s));
			documentView.settle(sources);
			if (scroll) sources.scrollIntoView({ block: "start" });
		}
		$("view").replaceChildren(
			el("p", { class: "kind" }, "Claim ", el("code", {}, id)),
			el("p", { class: "claim-text" }, claim.text),
			claim.text_short ? el("p", { class: "meta" }, "In short: " + claim.text_short) : null,
			el("p", { class: "meta" },
				el("span", {}, actor.canonical_name + (actor.kind ? " (" + actor.kind + ")" : "")),
				claim.start_date ? el("span", {}, claim.start_date + (claim.end_date && claim.end_date !== claim.start_date ? " to " + claim.end_date : "")) : null),
			el("p", { class: "kind" }, statements.length + (statements.length === 1 ? " statement" : " statements")
				+ ", from " + Object.keys(documents).length + (Object.keys(documents).length === 1 ? " document" : " documents")),
			el("ul", { class: "statements" }, items),
			sources);
		var selected = statements.filter(function (s) { return s.id === selectedId; })[0] || statements[0];
		if (selected) select(selected, false);
	}

	function statementBox(s) {
		return el("div", { class: "statement-box" },
			el("p", { class: "kind" }, "Statement ", el("a", { href: fragment("statement", s.id) }, el("code", {}, s.id))),
			el("p", {}, s.text),
			s.raw_actor_aliases && s.raw_actor_aliases.length
				? el("p", { class: "meta" }, "Statement inference named the speaker: " + s.raw_actor_aliases.join(", ")) : null);
	}

	function statementView(id) {
		var s = index.statement[id];
		if (!has("statement", id)) return notFound("statement", id);
		if (s.claim_id && has("claim", s.claim_id)) return claimView(s.claim_id, id);
		var view = $("view");
		view.replaceChildren(
			el("p", { class: "status-line" }, STATUS[s.claim_status] || "This statement is in no claim."),
			statementBox(s),
			documentView.render(index.document[s.source_document_id], s));
		documentView.settle(view);
	}

	function documentView(id) {
		if (!has("document", id)) return notFound("document", id);
		var view = $("view");
		var statements = index.byDocument[id] || [];
		view.replaceChildren(
			el("p", { class: "kind" }, "Document ", el("code", {}, id)),
			documentView.render(index.document[id], null),
			statements.length ? el("p", { class: "meta" }, "Statements from this document: ",
				statements.map(function (s, i) { return [i ? ", " : "", el("a", { href: fragment("statement", s.id) }, s.id)]; })) : null);
		documentView.settle(view);
	}

	/* A document's head and its panes, with the statement's excerpt highlighted when there is one. */
	documentView.render = function (d, s) {
		var located = s ? s.located : null;
		var translated = d.translation_status === "translated" && !!d.original_text;
		var head = el("div", { class: "document-head" },
			el("h2", {}, d.title || "Untitled"),
			translated && d.original_title ? el("p", { class: "original-title", lang: d.original_language || null }, d.original_title) : null,
			el("p", { class: "meta" },
				d.outlet ? el("span", {}, d.outlet) : null,
				d.author ? el("span", {}, d.author) : null,
				d.published_at ? el("span", {}, d.published_at) : null,
				d.url ? el("span", {}, el("a", { href: d.url, rel: "noreferrer noopener", target: "_blank" }, "At the publisher")) : null,
				el("span", {}, "Document ", el("a", { href: fragment("document", d.id) }, d.id))));
		var panes = [pane(d, s, "text", d.text, located ? located.text : null, located ? located.text_approximate : false)];
		if (translated) panes.push(pane(d, s, "original", d.original_text, located ? located.original : null, true));
		var sync = translated ? el("input", { type: "checkbox", checked: true, class: "sync" }) : null;
		return el("section", { class: "sources" }, head,
			sync ? el("p", { class: "controls" }, el("label", {}, sync, " Scroll the two texts together")) : null,
			el("div", { class: "panes" + (translated ? "" : " one") }, panes));
	};

	/* Once in the page: open each pane on its highlight, and tie the two panes' scrolling. */
	documentView.settle = function (root) {
		var texts = root.querySelectorAll(".pane-text");
		texts.forEach(function (t) {
			var m = t.querySelector("mark");
			t.scrollTop = m ? Math.max(0, m.offsetTop - t.clientHeight / 3) : 0;
		});
		var sync = root.querySelector("input.sync");
		if (texts.length === 2 && sync) tie(texts[0], texts[1], sync);
	};

	function tie(a, b, toggle) {
		var last = new Map([[a, a.scrollTop], [b, b.scrollTop]]);
		function follow(src, dst) {
			return function () {
				var delta = src.scrollTop - last.get(src);
				last.set(src, src.scrollTop);
				if (!delta || !toggle.checked) return;
				dst.scrollTop += delta * (dst.scrollHeight / src.scrollHeight);
				last.set(dst, dst.scrollTop); /* its own scroll event then sees no change, and doesn't move src back */
			};
		}
		a.addEventListener("scroll", follow(a, b));
		b.addEventListener("scroll", follow(b, a));
	}

	function pane(d, s, side, text, span, approximate) {
		var original = side === "original";
		var language = original ? d.original_language_name : (d.language_name || "Text");
		var lang = original ? d.original_language : d.language;
		var body = el("div", { class: "pane-text", lang: lang || null, tabindex: "0" });
		var excerpt = "";
		if (span) {
			var a = units(text, span[0]), b = units(text, span[1]);
			excerpt = text.slice(a, b);
			body.append(text.slice(0, a), el("mark", { class: approximate ? "approximate" : null }, excerpt), text.slice(b));
		} else {
			body.append(text);
		}
		var head = original ? d.citation.original : d.citation.text;
		var status = el("span", { class: "status", role: "status" });
		function cite(quote) {
			var ids = ["Document " + d.id];
			if (s) { ids.push("statement " + s.id); if (s.claim_id) ids.push("claim " + s.claim_id); }
			var where = s ? chestLink("statement", s.id) : chestLink("document", d.id);
			return "\"" + quote + "\"\n" + head + "\n" + ids.join(", ") + ". " + where;
		}
		var actions = el("div", { class: "pane-actions" },
			span ? el("button", { type: "button", class: "copy-excerpt", onclick: function () { copy(cite(excerpt), status); } }, "Copy excerpt with citation") : null,
			el("button", {
				type: "button", class: "copy-selection",
				onmousedown: function (e) { e.preventDefault(); }, /* keep the selection */
				onclick: function () {
					var quote = selectedIn(body);
					if (!quote) { say(status, "Select text in this pane first.", true); return; }
					copy(cite(quote), status);
				}
			}, "Copy selection with citation"),
			status);
		return el("section", { class: "pane", "data-side": side },
			el("h3", {}, language,
				!original && d.translation_status === "translated" ? el("span", { class: "badge" }, "machine translation") : null,
				approximate && span ? el("span", { class: "badge" }, "approximate") : null),
			body, actions);
	}

	function selectedIn(container) {
		var sel = window.getSelection();
		if (!sel || sel.isCollapsed || !sel.rangeCount) return "";
		return container.contains(sel.getRangeAt(0).commonAncestorContainer) ? sel.toString() : "";
	}

	function say(status, text, problem) {
		status.textContent = text;
		status.classList.toggle("problem", !!problem);
		clearTimeout(status._timer);
		status._timer = setTimeout(function () { status.textContent = ""; }, 4000);
	}

	function copy(text, status) {
		window.__lastCopied = text; /* for the page's tests */
		function fallback() {
			var area = el("textarea", { style: "position:fixed;top:-100px;opacity:0" });
			area.value = text;
			document.body.append(area);
			area.select();
			var ok = false;
			try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
			area.remove();
			say(status, ok ? "Copied." : "Your browser refused to copy.", !ok);
		}
		if (navigator.clipboard && navigator.clipboard.writeText) {
			navigator.clipboard.writeText(text).then(function () { say(status, "Copied."); }, fallback);
		} else {
			fallback();
		}
	}

	/* Start ----------------------------------------------------------------------------------------------- */

	$("corpus-title").textContent = meta.identity.title || meta.identity.slug;
	$("chest-identity").textContent = meta.identity.snapshot;
	var restricted = meta.sharing !== "public";
	$("chest-sharing").textContent = restricted ? "Restricted: for the team only" : "Public";
	$("chest-sharing").classList.add(restricted ? "restricted" : "public");
	$("entry").addEventListener("submit", entry);

	var data = bytes($("chest-data").textContent);
	if (!meta.lock) {
		gunzip(data).then(open);
		return;
	}
	document.body.dataset.state = "locked";
	$("lock").hidden = false;
	$("password").focus();
	$("lock").addEventListener("submit", function (event) {
		event.preventDefault();
		var message = $("lock-message");
		message.hidden = false;
		message.textContent = "Unlocking…";
		decrypt(data, $("password").value)
			.then(gunzip)
			.then(function (c) { $("password").value = ""; open(c); })
			.catch(function (e) {
				message.textContent = e && e.message === "insecure"
					? "This browser can't unlock the chest from this address: open the file from disk, or over https."
					: "Wrong password.";
			});
	});
})();

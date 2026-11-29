/* 入力エラー、再描画後のフォーカス、端末時刻、一覧の列名を扱う。 */
(() => {
  const byId = id => document.getElementById(id);
  const dateFormat = new Intl.DateTimeFormat("ja-JP", {
    year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit",
    minute: "2-digit", second: "2-digit", hourCycle: "h23", timeZoneName: "short"
  });
  const aliases = {
    slug: "api-slug", base_path: "base-path", release_note: "release-note", tags: "catalog-tags",
    title: "notify-title", body: "notify-body", mode: "cred-mode", ttl_minutes: "cred-ttl"
  };
  function feedback(trigger, text) {
    let notice = byId("action-feedback");
    if (!notice) {
      notice = document.createElement("p");
      notice.id = "action-feedback";
      notice.className = "notice error";
      notice.setAttribute("role", "alert");
    }
    trigger.after(notice);
    notice.textContent = text;
  }
  function fields(trigger, encoded) {
    let first;
    const region = trigger.closest("tr, form, .box") || document;
    for (const [path, text] of Object.entries(JSON.parse(encoded))) {
      const [key, env, child] = path.split(".");
      const ids = [path, aliases[key], key.replaceAll("_", "-"), key,
        key === "offers" ? ["offer", env, child].join("-") : null, key === "targets" ? env : null];
      const candidates = Array.from(region.querySelectorAll("input, textarea, select"));
      const input = ids.map(id => id && byId(id)).find(el => el && region.contains(el))
        || candidates.find(el => el.id.endsWith("-" + key));
      if (!input || !input.id) continue;
      const id = input.id + "-error";
      const note = byId(id) || document.createElement("small");
      note.id = id;
      note.className = "field-error";
      const title = input.labels?.[0]?.querySelector("span")?.textContent || key;
      note.textContent = text.startsWith(path + "：") ? title + text.slice(path.length) : text;
      input.after(note);
      input.setAttribute("aria-invalid", "true");
      input.setAttribute("aria-describedby", id);
      first ||= input;
    }
    if (first) {
      for (let parent = first.parentElement; parent; parent = parent.parentElement)
        if (parent.tagName === "DETAILS") parent.open = true;
      first.focus();
    }
  }
  document.addEventListener("input", event => {
    const input = event.target;
    if (input.getAttribute("aria-invalid") === "true") {
      byId(input.id + "-error")?.remove();
      input.removeAttribute("aria-invalid");
      input.removeAttribute("aria-describedby");
    }
  });
  function capture() {
    const focused = document.activeElement;
    const editor = document.querySelector("[data-editor]");
    return {hash: location.hash, id: focused.id, text: focused.textContent,
      tag: focused.tagName, editor: editor ? Array.from(editor.querySelectorAll("input, select, textarea"))
        .filter(el => el.id && !["file","password","hidden"].includes(el.type))
        .map(el => [el.id, el.value, el.checked]) : []};
  }
  function restore(snapshot, draft) {
    for (const table of document.querySelectorAll(".result-table table")) {
      const headings = Array.from(table.tHead?.rows[0]?.cells || [], h => h.textContent);
      for (const row of table.tBodies[0]?.rows || [])
        Array.from(row.cells).forEach((cell, i) => {
          if (cell.colSpan === 1) cell.dataset.label = headings[i] || "";
        });
    }
    if (!snapshot || location.hash !== snapshot.hash) return;
    if (draft) {
      for (const [id, value, checked] of snapshot.editor) {
        const el = byId(id);
        if (el) { el.value = value; el.checked = checked; el.dispatchEvent(new Event("change", {bubbles:true})); }
      }
    }
    if (document.activeElement !== document.body) return;
    const replacement = byId(snapshot.id) || Array.from(document.querySelectorAll("button, a"))
      .find(el => el.tagName === snapshot.tag && el.textContent === snapshot.text);
    replacement?.focus({preventScroll:true});
  }
  window.portalUX = {capture, restore, feedback, fields,
    localTime(value) {
      const date = new Date(value);
      return Number.isNaN(date.getTime()) ? value : dateFormat.format(date);
    }
  };
})();

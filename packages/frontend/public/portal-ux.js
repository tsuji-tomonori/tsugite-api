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
    const summary = region.querySelector("#listing-errors");
    const list = document.createElement("ul");
    function focusField(input) {
      for (let parent = input.parentElement; parent; parent = parent.parentElement)
        if (parent.tagName === "DETAILS") parent.open = true;
      input.focus();
    }
    if (summary) {
      byId("action-feedback")?.remove();
      for (const old of region.querySelectorAll("[aria-invalid=true]")) clearField(old);
    }
    for (const [path, text] of Object.entries(JSON.parse(encoded))) {
      const [key, env, child] = path.split(".");
      const ids = [path, aliases[key], key.replaceAll("_", "-"), key,
        key === "offers" ? ["offer", env, child].join("-") : null, key === "targets" ? env : null];
      const candidates = Array.from(region.querySelectorAll("input, textarea, select"));
      const input = ids.map(id => id && byId(id)).find(el => el && region.contains(el))
        || candidates.find(el => el.id.endsWith("-" + key));
      const item = document.createElement("li");
      if (summary) list.append(item);
      if (!input || !input.id) {
        item.textContent = text;
        continue;
      }
      const id = input.id + "-error";
      const note = byId(id) || document.createElement("small");
      note.id = id;
      note.className = "field-error";
      const title = input.labels?.[0]?.querySelector("span")?.textContent || key;
      note.textContent = text.startsWith(path + "：") ? title + text.slice(path.length) : text;
      (input.closest("label") || input).after(note);
      input.setAttribute("aria-invalid", "true");
      const described = (input.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
      input.setAttribute("aria-describedby", [...new Set([...described, id])].join(" "));
      if (summary) {
        const link = document.createElement("a");
        link.href = "#" + input.id;
        link.textContent = title + "：" + note.textContent;
        link.addEventListener("click", event => { event.preventDefault(); focusField(input); });
        item.dataset.control = input.id;
        item.append(link);
      }
      first ||= input;
    }
    if (summary) {
      const heading = document.createElement("h2");
      heading.textContent = "入力内容を確認してください";
      summary.className = "notice error";
      summary.replaceChildren(heading, list);
      summary.hidden = false;
      summary.focus();
    } else if (first) focusField(first);
  }
  function clearField(input) {
    if (input.getAttribute("aria-invalid") === "true") {
      byId(input.id + "-error")?.remove();
      input.removeAttribute("aria-invalid");
      const other = (input.getAttribute("aria-describedby") || "").split(/\s+/).filter(id => id && id !== input.id + "-error");
      if (other.length) input.setAttribute("aria-describedby", other.join(" "));
      else input.removeAttribute("aria-describedby");
    }
  }
  document.addEventListener("input", event => {
    const input = event.target;
    clearField(input);
    const summary = byId("listing-errors");
    if (!summary || summary.hidden) return;
    for (const item of summary.querySelectorAll("li[data-control]")) {
      if (item.dataset.control === input.id) item.remove();
    }
    if (!summary.querySelector("li")) summary.hidden = true;
  });
  const controls = form => Array.from(form.querySelectorAll("input, select, textarea"))
    .filter(el => !["hidden", "password"].includes(el.type));

  // 一覧と詳細のURL、行の位置だけをページのメモリに置く。
  let listReturn;
  document.addEventListener("click", event => {
    if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey) return;
    const link = event.target.closest?.("a[data-list-row]");
    const table = link?.closest(".result-table");
    if (!table) return;
    const filters = table.closest(".content")?.querySelector("details[data-list-filters]");
    listReturn = {origin: location.hash, detail: link.hash, top: link.getBoundingClientRect().top,
      left: table.scrollLeft, expanded: filters?.open, opened: false};
  });

  function restoreListRow() {
    const saved = listReturn;
    if (!saved) return;
    if (!document.querySelector(".content")) {
      listReturn = undefined;
      return;
    }
    if (location.hash === saved.detail) {
      saved.opened = true;
      return;
    }
    if (location.hash !== saved.origin) {
      listReturn = undefined;
      return;
    }
    if (!saved.opened) return;
    saved.opened = false;
    const link = Array.from(document.querySelectorAll(".result-table a[data-list-row]"))
      .find(row => row.hash === saved.detail);
    if (!link) return; // 再取得した一覧に対象がない場合は、別の行にフォーカスしない。
    requestAnimationFrame(() => {
      if (listReturn !== saved || location.hash !== saved.origin || !link.isConnected) return;
      const table = link.closest(".result-table");
      const filters = table.closest(".content")?.querySelector("details[data-list-filters]");
      if (filters && saved.expanded != null) filters.open = saved.expanded;
      link.focus({preventScroll: true});
      table.scrollLeft = saved.left;
      window.scrollBy({top: link.getBoundingClientRect().top - saved.top, behavior: "instant"});
    });
  }

  function capture() {
    const focused = document.activeElement;
    const editor = document.querySelector("[data-editor]");
    const groups = editor ? Array.from(editor.querySelectorAll('[id$="-steps"], [id$="-fields"], #selected-tags'),
      group => [group.id, Array.from(group.children, el => el.cloneNode(true))]) : [];
    return {hash: location.hash, id: focused.id, text: focused.matches("button,a") ? focused.textContent : "",
      tag: focused.tagName, groups, sections: editor ? Array.from(editor.querySelectorAll("details[id][open]"), el => el.id) : [], flows: editor ? Array.from(editor.querySelectorAll(".flow-editor"), el =>
        ({id:el.id, flow:el.dataset.flow, selected:el.dataset.selected || "0"})) : [], values: editor ? controls(editor).map(el =>
        ({id:el.id, value:el.value, checked:el.checked, files:el.files})) : []};
  }
  function restore(snapshot, draft) {
    for (const table of document.querySelectorAll(".result-table table")) {
      const headings = Array.from(table.tHead?.rows[0]?.cells || [], h => h.textContent);
      for (const row of table.tBodies[0]?.rows || [])
        Array.from(row.cells).forEach((cell, i) => {
          if (cell.colSpan === 1) cell.dataset.label = headings[i] || "";
        });
    }
    if (!draft) restoreListRow();
    if (!snapshot || location.hash !== snapshot.hash) return;
    if (draft) {
      const editor = document.querySelector("[data-editor]");
      if (!editor) return;
      for (const id of snapshot.sections || []) if (byId(id)) byId(id).open = true;
      for (const [id, children] of snapshot.groups) byId(id)?.replaceChildren(...children);
      controls(editor).forEach((el, index) => {
        const saved = snapshot.values[index];
        if (!saved || el.id !== saved.id || el.closest(".flow-editor")) return;
        if (el.type === "file") el.files = saved.files;
        else el.value = saved.value;
        el.checked = saved.checked;
        el.dispatchEvent(new Event("change", {bubbles:true}));
      });
      for (const saved of snapshot.flows || []) {
        const target = byId(saved.id);
        if (!target) continue;
        target.dataset.flow = saved.flow;
        target.dataset.selected = saved.selected;
        target.dispatchEvent(new Event("change", {bubbles:true}));
      }
    }
    if (document.activeElement !== document.body) return;
    const replacement = byId(snapshot.id) || Array.from(document.querySelectorAll("button, a"))
      .find(el => el.tagName === snapshot.tag && el.textContent === snapshot.text);
    replacement?.focus({preventScroll:true});
  }
  function loading() {
    const content = document.querySelector(".content");
    if (!content) return;
    const status = document.createElement("p");
    status.setAttribute("role", "status");
    status.textContent = "読み込み中…";
    content.replaceChildren(status);
  }
  function focusNavigation(destination) {
    const target = document.querySelector(destination === "group"
      ? '#portal-nav .nav-item[aria-expanded="true"]' : ".content h1");
    if (!target) return;
    if (destination === "heading") target.tabIndex = -1;
    target.focus({preventScroll: true});
  }
  window.portalUX = {capture, restore, feedback, fields, loading, focusNavigation,
    localTime(value) {
      const date = new Date(value);
      return Number.isNaN(date.getTime()) ? value : dateFormat.format(date);
    }
  };
})();

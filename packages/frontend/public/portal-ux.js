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
  function listingStep(step) {
    const tabs = byId("registration-tabs");
    if (!tabs || !byId("listing-" + step)) return;
    for (const button of tabs.querySelectorAll("[data-listing-target]"))
      button.setAttribute("aria-pressed", String(button.dataset.listingTarget === step));
    for (const panel of tabs.parentElement.querySelectorAll("[data-listing-panel]"))
      panel.hidden = panel.dataset.listingPanel !== step;
  }
  document.addEventListener("click", event => {
    const trigger = event.target.closest("[data-listing-target]");
    if (!trigger) return;
    const step = trigger.dataset.listingTarget;
    listingStep(step);
    if (trigger.classList.contains("listing-next")) {
      const active = byId("registration-tabs").querySelector('[aria-pressed="true"]');
      active.focus({preventScroll:true});
      active.scrollIntoView({block:"nearest"});
    }
  });
  function fields(trigger, encoded) {
    let first;
    const region = trigger.closest(".listing-registration") || trigger.closest("tr, form, .box") || document;
    const summary = region.querySelector("#listing-errors");
    const list = document.createElement("ul");
    function focusField(input) {
      const panel = input.closest("[data-listing-panel]");
      if (panel) listingStep(panel.dataset.listingPanel);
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
  function closeAccount(event) {
    const account = document.querySelector(".personal-menu[open]");
    if (account && !account.contains(event.target)) account.open = false;
  }
  document.addEventListener("pointerdown", closeAccount);
  document.addEventListener("focusin", closeAccount);
  document.addEventListener("keydown", event => {
    if (event.isComposing || event.defaultPrevented || event.altKey || event.shiftKey ||
        !(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "k" ||
        document.querySelector("dialog[open]")) return;
    const search = document.getElementById("global-query");
    if (search) {
      event.preventDefault();
      search.focus();
      search.select();
    }
  });
  document.addEventListener("input", event => {
    const input = event.target;
    clearField(input);
    const summary = byId("listing-errors");
    if (!summary || summary.hidden) return;
    for (const item of summary.querySelectorAll("li[data-control]")) {
      if (item.dataset.control === input.id) item.remove();
    }
    if (!summary.querySelector("li")) summary.hidden = true;
  }, true);
  // 比較列を隠す境界を越えたとき、選択中のリンクだけを可視の戻り先に引き継ぐ。
  const detailNarrow = window.matchMedia("(width < 1100px)");
  const detailPanel = ".paired-layout > .paired-list";
  let panelFocus;
  document.addEventListener("focusin", event => {
    panelFocus = event.target.closest?.(detailPanel) ? event.target : undefined;
  });
  document.addEventListener("focusout", event => {
    if (event.target === panelFocus && (event.relatedTarget || !detailNarrow.matches)) {
      panelFocus = undefined;
    }
  });
  window.addEventListener("blur", () => { panelFocus = undefined; });
  detailNarrow.addEventListener("change", event => {
    if (!event.matches) return;
    const active = document.activeElement;
    const previous = panelFocus;
    panelFocus = undefined;
    if (!previous?.isConnected || (active !== previous && active !== document.body)) return;
    const back = previous.closest(".content")?.querySelector(".list-return");
    back?.focus({preventScroll: true});
  });

  const controls = form => Array.from(form.querySelectorAll("input, select, textarea"))
    .filter(el => !["hidden", "password"].includes(el.type));

  // 行内のリンクや入力欄、文字の選択を妨げず、余白のクリックも同じ操作に渡す。
  document.addEventListener("click", event => {
    if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey) return;
    const row = event.target.closest?.(".result-table:not(.log-table) tbody tr");
    if (!row || event.target.closest("a, button, input, label, select, textarea, details, [contenteditable]") ||
        !window.getSelection().isCollapsed) return;
    const action = row.querySelector("[data-row-action], a[data-list-row]") || row.querySelector("button[data-list-row]");
    action?.click();
  });

  // 一覧への復帰に必要な位置と遷移先だけを、このタブの描画中に保持する。
  const destination = el => el.hash || el.dataset.listRow;
  let listReturn;
  document.addEventListener("submit", event => {
    if (event.target.matches?.("[data-list-forget-return]")) listReturn = undefined;
  }, true);
  document.addEventListener("click", event => {
    if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey ||
        event.shiftKey || event.altKey) return;
    const target = event.target;
    const sibling = target.closest?.(".paired-list a");
    if (sibling && listReturn) {
      listReturn.detail = sibling.hash;
      return;
    }
    const link = target.closest?.("[data-list-row]") || (!target.closest?.("button, a")
      && target.closest?.(".log-table tbody tr")?.querySelector("[data-list-row]"));
    if (!link) return;
    const table = link.closest(".result-table");
    const filters = link.closest(".content")?.querySelector("details[data-list-filters]");
    listReturn = {origin: location.hash, detail: destination(link), top: link.getBoundingClientRect().top,
      left: table?.scrollLeft || 0, expanded: filters?.open, opened: false};
  }, true);

  // 復帰時に表が狭くなり、以前の横位置では選択したリンクを読めない場合だけ補正する。
  function restoreTablePosition(table, link, left) {
    table.scrollLeft = left;
    const start = table.getBoundingClientRect().left + table.clientLeft;
    const end = start + table.clientWidth;
    const rect = link.getBoundingClientRect();
    if (rect.left < start || rect.width > table.clientWidth) table.scrollLeft += Math.floor(rect.left - start);
    else if (rect.right > end) table.scrollLeft += Math.ceil(rect.right - end);
  }

  function restoreListRow() {
    const saved = listReturn;
    if (!saved) return;
    const content = document.querySelector(".content");
    if (!content) {
      listReturn = undefined;
      return;
    }
    if (location.hash === saved.detail || content.querySelector(".list-return")?.hash === saved.origin) {
      saved.opened = true;
      return;
    }
    if (location.hash !== saved.origin) {
      listReturn = undefined;
      return;
    }
    if (!saved.opened) return;
    // 一時障害の表示では未取得なので、同じ条件の再試行まで選択した行を保持する。
    const retryPending = Boolean(content.querySelector("[data-list-retry-pending]"));
    if (!retryPending) saved.opened = false;
    const link = Array.from(content.querySelectorAll("[data-list-row]"))
      .find(row => destination(row) === saved.detail && !row.closest("[hidden]"));
    requestAnimationFrame(() => {
      if (listReturn !== saved || location.hash !== saved.origin || !content.isConnected) return;
      const filters = content.querySelector("details[data-list-filters]");
      if (filters && saved.expanded != null) filters.open = saved.expanded;
      if (!link) {
        if (!retryPending) listReturn = undefined;
        if (document.activeElement === document.body) {
          window.scrollTo({top: 0, behavior: "instant"});
          focusNavigation("heading");
        }
        return;
      }
      if (!link.isConnected) return;
      const table = link.closest(".result-table");
      link.focus({preventScroll: true});
      if (table) restoreTablePosition(table, link, saved.left);
      window.scrollBy({top: link.getBoundingClientRect().top - saved.top, behavior: "instant"});
    });
  }

  function capture() {
    const focused = document.activeElement;
    const editor = document.querySelector("[data-editor]");
    const groups = editor ? Array.from(editor.querySelectorAll('[id$="-steps"], [id$="-fields"], #selected-tags'),
      group => [group.id, Array.from(group.children, el => el.cloneNode(true))]) : [];
    return {hash: location.hash, id: focused.id, text: focused.matches("button,a") ? focused.textContent : "",
      tabs: focused.closest(".work-tabs")?.getAttribute("aria-label"),
      step: editor?.querySelector("[data-listing-panel]:not([hidden])")?.dataset.listingPanel,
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
    if (!snapshot) return;
    const tabLink = !draft && snapshot.tabs && snapshot.tag === "A";
    if (location.hash !== snapshot.hash && !tabLink) return;
    if (draft) {
      const editor = document.querySelector("[data-editor]");
      if (!editor) return;
      if (snapshot.step) listingStep(snapshot.step);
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
    const area = snapshot.tabs
      ? Array.from(document.querySelectorAll(".work-tabs")).find(el => el.getAttribute("aria-label") === snapshot.tabs)
      : document;
    // 読み込み中に別のタブへ進んだ場合も、表示されたページのタブに戻す。
    const replacement = tabLink
      ? area?.querySelector('[aria-current="page"], [aria-pressed="true"]')
      : byId(snapshot.id) || Array.from(area?.querySelectorAll("button, a") || [])
        .find(el => (snapshot.tabs || el.tagName === snapshot.tag) && el.textContent === snapshot.text);
    replacement?.focus({preventScroll:true});
  }
  function loading() {
    const content = document.querySelector(".content");
    if (!content) return;
    const status = document.createElement("p");
    status.setAttribute("role", "status");
    status.textContent = "読み込み中…";
    for (const child of Array.from(content.childNodes)) {
      if (!child.matches?.(".list-return, .page-heading, .work-tabs")) child.remove();
    }
    content.append(status);
  }
  function focusNavigation(destination) {
    const selectors = {group: '#portal-nav .nav-item[aria-expanded="true"]',
      "list-results": ".content [data-list-results]"};
    if (destination.startsWith("incoming-inquiry-row:")) {
      const id = destination.slice("incoming-inquiry-row:".length);
      document.getElementById("incoming-inquiry-select-" + id)?.focus();
      return;
    }
    if (destination === "unit-lifecycle-result") {
      const result = document.getElementById(destination);
      result?.focus({preventScroll: true});
      result?.scrollIntoView({block: "start"});
      return;
    }
    if (destination === "incoming-inquiry-detail") {
      document.getElementById("incoming-inquiry-detail")?.focus();
      return;
    }
    if (destination.startsWith("own-inquiry-row:")) {
      const id = destination.slice("own-inquiry-row:".length);
      document.getElementById("own-inquiry-select-" + id)?.focus();
      return;
    }
    const target = document.querySelector(
      destination === "own-inquiry-detail" ? "#own-inquiry-detail" : selectors[destination] || ".content h1"
    );
    if (!target) return;
    if (destination !== "group") target.tabIndex = -1;
    target.focus({preventScroll: destination !== "list-results"});
  }
  window.portalUX = {capture, restore, feedback, fields, loading, focusNavigation,
    localTime(value) {
      const date = new Date(value);
      return Number.isNaN(date.getTime()) ? value : dateFormat.format(date);
    }
  };
})();

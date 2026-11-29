// タブ間でログインを引き継ぐ。共有ストレージには世代番号だけを保存する。
(() => {
    const generation = "tsugite-login-generation";
    const signedOut = "signed-out";
    const tab = window.sessionStorage;
    window.portalSession = tab;
    if (!("BroadcastChannel" in window)) return;
    const shared = window.localStorage;
    const channel = new BroadcastChannel("tsugite-portal-session");

    function current() {
        return shared.getItem(generation);
    }

    function clearTab() {
        tab.removeItem("access");
        tab.removeItem("portal_login");
        tab.removeItem(generation);
    }

    function publish() {
        const id = crypto.getRandomValues(new Uint32Array(4)).join("-");
        tab.setItem(generation, id);
        shared.setItem(generation, id);
    }

    window.portalSession = {
        getItem(key) {
            if (key === "access" && tab.getItem(generation) !== current()) return null;
            return tab.getItem(key);
        },
        setItem(key, value) {
            tab.setItem(key, value);
            if (key === "access") publish();
        },
        removeItem(key) {
            if (key === "access") {
                if (tab.getItem(generation) === current()) shared.setItem(generation, signedOut);
                clearTab();
            } else {
                tab.removeItem(key);
            }
        },
    };

    channel.onmessage = ({ data }) => {
        const id = current();
        if (!id || id === signedOut || data.id !== id) return;
        const access = window.portalSession.getItem("access");
        if (data.type === "request" && access) {
            channel.postMessage({ type: "session", id, access, portal: tab.getItem("portal_login") });
        } else if (data.type === "session" && !access) {
            tab.setItem(generation, id);
            tab.setItem("access", data.access);
            if (data.portal) tab.setItem("portal_login", data.portal);
            window.location.reload();
        }
    };

    function synchronize() {
        const id = current();
        if (tab.getItem(generation) !== id && tab.getItem("access")) {
            clearTab();
            window.location.reload();
        } else if (id && id !== signedOut && !tab.getItem("access")) {
            channel.postMessage({ type: "request", id });
        }
    }

    window.addEventListener("storage", event => {
        if (event.storageArea === shared && (event.key === generation || event.key === null)) synchronize();
    });
    window.addEventListener("pageshow", event => {
        if (event.persisted) synchronize();
    });

    if (!current() && !tab.getItem(generation) && tab.getItem("access")) publish();
    synchronize();
})();

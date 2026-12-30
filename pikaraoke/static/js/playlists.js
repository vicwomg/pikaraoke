// Shared by Songs, Rankings, Play History and the Playlists page.
window.playlists = (() => {
  async function api(path = "", method = "GET", data) {
    const response = await fetch(window.pikaraokeConfig.basePath + "/api/playlists" + path, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const value = await response.json();
    if (!response.ok) {
      const error = new Error(value.error || value.message || "Could not update playlists.");
      error.status = response.status;
      throw error;
    }
    return value;
  }

  function node(tag, css, text) {
    const el = document.createElement(tag);
    el.className = css;
    if (text != null) el.textContent = text;
    return el;
  }

  function button(label, action, icon) {
    const el = node("button", "button is-small", icon ? "" : label);
    el.type = "button";
    el.title = label;
    el.setAttribute("aria-label", label);
    if (icon) el.append(node("i", "ph ph-" + icon));
    el.onclick = action;
    return el;
  }

  async function pick(path, title) {
    const dialog = node("dialog", "pl-picker");
    const close = button("Cancel", () => dialog.close());
    const message = node("p", "help has-text-danger");
    const options = node("div", "mb-4");
    const form = node("form", "mb-4");
    const name = node("input", "input mb-2");
    name.required = true;
    name.maxLength = 100;
    name.placeholder = "New playlist name";
    name.setAttribute("aria-label", name.placeholder);
    form.append(name, node("button", "button is-primary", "Create and add"));
    form.hidden = true;
    dialog.append(node("h2", "title is-5 mb-2", "Add to playlist"),
      node("p", "mb-3", title), options, form, message, close);
    dialog.onclose = () => dialog.remove();
    document.body.append(dialog);
    dialog.showModal();

    let busy = false;
    async function save(id) {
      if (busy) return;
      busy = true;
      try {
        if (!id) id = (await api("", "POST", { name: name.value.trim() })).id;
        await api("/" + id + "/songs", "POST", { path });
        dialog.close();
        window.showNotification("Added to playlist", "is-success");
      } catch (e) {
        message.textContent = e.message;
      } finally {
        busy = false;
      }
    }
    form.onsubmit = event => { event.preventDefault(); save(); };
    try {
      const data = await api();
      for (const list of data.playlists.filter(p => p.role !== "viewer")) {
        const item = node("button", "pl-row", list.name + " · " + list.owner_name);
        item.onclick = () => save(list.id);
        options.append(item);
      }
      form.hidden = false;
    } catch (e) {
      message.textContent = e.message;
      if (e.status === 401) {
        options.append(button("Singer profile", () => {
          dialog.close();
          document.querySelector("#current-user").click();
        }));
      }
    }
  }

  function mount() {
    const root = document.getElementById("playlist-page");
    if (!root || root.dataset.mounted) return;
    root.dataset.mounted = "1";
    const get = id => root.querySelector("#pl-" + id);
    let selected = null;
    let generation = 0;
    let busy = false;
    let pending = false;

    function show(section, message = "") {
      for (const id of ["login", "library", "detail"]) get(id).hidden = id !== section;
      get("status").textContent = message;
    }

    async function refresh() {
      if (!root.isConnected) return;
      if (busy) { pending = true; return; }
      const current = ++generation;
      try {
        const data = await api(selected ? "/" + selected : "");
        if (current !== generation || !root.isConnected) return;
        if (selected) renderDetail(data);
        else renderLists(data);
      } catch (e) {
        if (current !== generation) return;
        if (e.status === 401) show("login");
        else if (selected && e.status === 404) {
          window.showNotification(e.message, "is-warning");
          open(null);
        } else get("status").textContent = e.message;
      }
    }

    // Spotify account exports may contain multiple playlists. Send only the
    // selected track/artist pairs to this server, never the rest of the export.
    let exports = [];
    let previewVersion = 0;
    function clearPreview() {
      get("preview").replaceChildren();
      get("confirm").hidden = true;
      return ++previewVersion;
    }
    function resetImport() {
      clearPreview();
      exports = [];
      get("file").value = "";
      get("source").hidden = true;
      get("source").replaceChildren();
      get("import").open = false;
    }
    async function preview(text) {
      const version = clearPreview();
      try {
        const { matches } = await api("/" + selected + "/preview", "POST", { text });
        if (version !== previewVersion) return;
        const ids = [];
        for (const match of matches) {
          if (match.song_id) ids.push(match.song_id);
          get("preview").append(node("p", "mb-2", match.track + " → " + match.status));
        }
        get("confirm").hidden = !ids.length;
        if (!matches.length) get("preview").textContent = "No tracks found.";
        get("confirm").onclick = () => run(async () => {
          const result = await api("/" + selected + "/import", "POST", { songs: ids });
          window.showNotification("Added " + result.added + " · Skipped " + result.skipped, "is-info");
          resetImport();
        });
      } catch (e) {
        if (version === previewVersion) get("preview").textContent = e.message;
      }
    }
    get("source").onchange = () => {
      const quote = s => '"' + String(s || "").replaceAll('"', '""') + '"';
      const list = exports[get("source").selectedIndex];
      const rows = list.items.filter(item => item?.track).map(({ track }) =>
        quote(track.trackName) + "," + quote(track.artistName));
      preview(["Title,Artist", ...rows].join("\n"));
    };
    get("file").onchange = async () => {
      const file = get("file").files[0];
      const version = clearPreview();
      const source = get("source");
      source.hidden = true;
      source.replaceChildren();
      if (!file) return;
      try {
        if (file.size > 10000000) throw Error();
        const text = await file.text();
        if (version !== previewVersion) return;
        if (!file.name.toLowerCase().endsWith(".json")) return preview(text);
        exports = JSON.parse(text).playlists.filter(list => Array.isArray(list?.items));
        if (!exports.length) throw Error();
        for (const list of exports) source.append(node("option", "", list.name));
        source.hidden = false;
        source.onchange();
      } catch {
        get("preview").textContent = "Choose a valid Spotify playlist export or CSV under 10 MB.";
      }
    };

    function open(id) {
      resetImport();
      selected = id;
      get("manage").open = false;
      get("share").reset();
      show(null, "Loading…");
      refresh();
    }

    async function run(action, reload = true) {
      if (busy) return;
      busy = true;
      generation++;
      try {
        await action();
      } catch (e) {
        window.showNotification(e.message, "is-danger");
        reload = true;
      } finally {
        busy = false;
        if (reload || pending) refresh();
        pending = false;
      }
    }

    function renderLists({ playlists, singer }) {
      show("library", singer + " · " + playlists.length + " playlists");
      const lists = get("lists");
      lists.replaceChildren();
      if (!playlists.length) lists.append(node("p", "", "Create your first playlist above."));
      for (const list of playlists) {
        const row = node("button", "pl-row");
        const label = node("span", "pl-label");
        const scope = list.role === "owner" ? "Yours" : list.owner_name + " · " + list.role;
        label.append(node("strong", "", list.name), node("small", "is-block", scope));
        row.append(node("i", "ph ph-playlist is-size-4"), label,
          node("span", "tag", list.song_count + (list.song_count === 1 ? " song" : " songs")),
          node("i", "ph ph-caret-right"));
        row.onclick = () => open(list.id);
        lists.append(row);
      }
    }

    function queue(options) {
      run(async () => {
        const { added, skipped, reason } = await api("/" + selected + "/queue", "POST", options);
        const message = "Queued " + added + (skipped ? " · Skipped " + skipped + " — " + reason : "");
        window.showNotification(message, skipped ? "is-warning" : "is-success");
      }, false);
    }

    function renderDetail({ playlist, songs, members }) {
      show("detail");
      const base = "/" + playlist.id;
      const edit = playlist.role !== "viewer";
      get("name").textContent = playlist.name;
      get("meta").textContent = [playlist.owner_name, playlist.role,
        songs.length + (songs.length === 1 ? " song" : " songs")].join(" · ");
      get("all").disabled = get("shuffle").disabled = !songs.length;
      get("add").hidden = get("import").hidden = !edit;
      if (!edit) resetImport();
      get("manage").hidden = !["owner", "admin"].includes(playlist.role);
      get("members").replaceChildren();
      for (const m of members) {
        const row = node("div", "pl-row");
        const role = m.role === "viewer" ? "editor" : "viewer";
        row.append(node("span", "pl-label", m.name + " · " + m.role),
          button("Make " + role, () => run(() =>
            api(base + "/members", "POST", { name: m.name, role }))),
          button("Revoke access", () => run(() =>
            api(base + "/members/" + m.id, "DELETE")), "x"));
        get("members").append(row);
      }
      get("rename").onclick = () => {
        const name = window.prompt("Rename playlist", playlist.name);
        if (name) run(() => api(base, "PATCH", { name }));
      };
      get("delete").onclick = () => {
        if (window.confirm("Delete “" + playlist.name + "”? Library songs will be kept.")) {
          run(async () => { await api(base, "DELETE"); resetImport(); selected = null; });
        }
      };
      const tracks = get("tracks");
      tracks.replaceChildren();
      if (!songs.length) tracks.append(node("p", "", edit
        ? "In Songs, tap the three dots beside a track and choose Add to playlist."
        : "This playlist is empty."));
      const previous = songs.map(song => song.song_id);
      function move(i, j) {
        const ids = previous.slice();
        ids.splice(j, 0, ...ids.splice(i, 1));
        run(() => api(base + "/order", "PUT", { previous, songs: ids }));
      }
      songs.forEach((song, i) => {
        const row = node("div", "pl-row");
        row.append(node("span", "pl-label", (i + 1) + ". " + song.label));
        if (edit) {
          const up = button("Move up", () => move(i, i - 1), "arrow-up");
          const down = button("Move down", () => move(i, i + 1), "arrow-down");
          up.disabled = i === 0;
          down.disabled = i === songs.length - 1;
          row.append(up, down, button("Remove song", () => run(() =>
            api(base + "/songs/" + song.song_id, "DELETE")), "trash"));
        }
        row.append(button("Queue song", () => queue({ song_id: song.song_id }), "queue"));
        tracks.append(row);
      });
    }

    get("new").onsubmit = event => {
      event.preventDefault();
      run(async () => {
        const name = get("new").querySelector("input").value;
        selected = (await api("", "POST", { name })).id;
        get("new").reset();
        get("manage").open = false;
        get("share").reset();
      });
    };
    get("share").onsubmit = event => {
      event.preventDefault();
      const name = get("share").querySelector("input").value;
      const role = get("share").querySelector("select").value;
      run(async () => {
        await api("/" + selected + "/members", "POST", { name, role });
        get("share").reset();
      });
    };
    get("back").onclick = () => open(null);
    get("all").onclick = () => queue({});
    get("shuffle").onclick = () => queue({ shuffle: true });
    if (window.socket) {
      window.onPageSocket("playlists_changed", refresh);
      window.onPageSocket("connect", refresh);
    }
    refresh();
  }

  return { mount, pick };
})();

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

  async function pick(path, title, videoId) {
    const dialog = node("dialog", "pl-picker");
    const header = node("div", "pl-heading");
    const heading = node("h2", "title is-5 mb-0", "Add to playlist");
    heading.id = "pl-picker-title";
    dialog.setAttribute("aria-labelledby", heading.id);
    header.append(heading, button("Close", () => dialog.close(), "x"));
    const message = node("p", "help has-text-danger");
    message.setAttribute("role", "alert");
    const options = node("div", "pl-options");
    const form = node("form", "pl-create");
    const name = node("input", "input");
    const create = node("button", "pl-new-action", "+ New playlist");
    create.hidden = true;
    function editing(open) {
      create.hidden = open;
      form.hidden = !open;
      message.textContent = "";
      (open ? name : create).focus();
    }
    create.onclick = () => editing(true);
    name.required = true;
    name.maxLength = 100;
    name.placeholder = "New playlist name";
    name.setAttribute("aria-label", name.placeholder);
    const submit = node("button", "button is-primary", "Create");
    submit.setAttribute("aria-label", "Create and add song");
    const cancel = button("Cancel creation", () => editing(false), "x");
    form.append(name, submit, cancel);
    form.hidden = true;
    const song = node("p", "pl-song", title);
    song.title = title;
    dialog.append(header, song, options, create, form, message);
    dialog.onclose = () => dialog.remove();
    document.body.append(dialog);
    dialog.showModal();

    let busy = false;
    async function save(id) {
      if (busy) return;
      busy = true;
      try {
        if (!id) id = (await api("", "POST", { name: name.value.trim() })).id;
        const result = videoId
          ? await api("/" + id + "/videos", "POST", { video_id: videoId, title })
          : await api("/" + id + "/songs", "POST", { path });
        dialog.close();
        window.showNotification(result.status && result.status !== "ready" ? "Added · Download pending" : "Added to playlist", "is-success");
      } catch (e) {
        message.textContent = e.message;
      } finally {
        busy = false;
      }
    }
    form.onsubmit = event => { event.preventDefault(); save(); };
    try {
      const data = await api();
      for (const list of data.playlists) {
        const item = node("button", "pl-row");
        item.append(node("i", "ph ph-playlist"), node("span", "pl-label", list.name),
          node("i", "ph ph-plus"));
        item.onclick = () => save(list.id);
        options.append(item);
      }
      if (data.playlists.length) create.hidden = false;
      else {
        cancel.hidden = true;
        form.hidden = false;
      }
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

    function open(id) {
      selected = id;
      get("manage").open = false;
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
        label.append(node("strong", "", list.name));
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

    function renderDetail({ playlist, songs }) {
      show("detail");
      const base = "/" + playlist.id;
      const ready = songs.filter(song => song.status === "ready").length;
      get("name").textContent = playlist.name;
      get("meta").textContent = ready + " of " + songs.length + " ready offline";
      get("all").disabled = get("shuffle").disabled = !ready;
      get("rename").onclick = () => {
        const name = window.prompt("Rename playlist", playlist.name);
        if (name) run(() => api(base, "PATCH", { name }));
      };
      get("delete").onclick = () => {
        if (window.confirm("Delete “" + playlist.name + "”? Library songs will be kept.")) {
          run(async () => { await api(base, "DELETE"); selected = null; });
        }
      };
      const tracks = get("tracks");
      tracks.replaceChildren();
      if (!songs.length) tracks.append(node("p", "",
        "Choose Add to playlist in YouTube search or the three-dot menu in Songs."));
      const previous = songs.map(song => song.entry_id);
      function move(i, j) {
        const ids = previous.slice();
        ids.splice(j, 0, ...ids.splice(i, 1));
        run(() => api(base + "/order", "PUT", { previous, songs: ids }));
      }
      songs.forEach((song, i) => {
        const row = node("div", "pl-row");
        const label = node("span", "pl-label", (i + 1) + ". " + song.label);
        const status = { pending: "Waiting for download", downloading: "Downloading…",
          failed: "Download failed", offline: "Download needed", missing: "Missing file" };
        if (status[song.status]) label.append(node("small", "is-block", status[song.status]));
        const up = button("Move up", () => move(i, i - 1), "arrow-up");
        const down = button("Move down", () => move(i, i + 1), "arrow-down");
        up.disabled = i === 0;
        down.disabled = i === songs.length - 1;
        const entry = base + "/songs/" + song.entry_id;
        row.append(label, up, down, button("Remove song", () => run(() =>
          api(entry, "DELETE")), "trash"));
        if (song.status === "ready") {
          row.append(button("Queue song", () => queue({ entry_id: song.entry_id }), "queue"));
        } else if (["offline", "failed"].includes(song.status)) {
          row.append(button("Download", () => run(() => api(entry + "/download", "POST", {}))));
        }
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

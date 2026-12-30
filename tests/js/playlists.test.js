import { readFileSync } from "node:fs";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import "../../pikaraoke/static/js/playlists.js";

const markup = readFileSync("pikaraoke/templates/playlists.html", "utf8");
const find = selector => document.querySelector(selector);
const list = { name: "<b>Party</b>", owner_name: "Alice", id: 7, role: "owner", song_count: 2 };
const tracks = [{ song_id: 2, label: "Sun" }, { song_id: 1, label: "Moon" }];
const detail = { playlist: list, songs: tracks, members: [] };
const events = {};
function reply(value, status = 200) {
  fetch.mockResolvedValueOnce({ ok: status === 200, status, json: async () => value });
}

beforeEach(() => {
  document.body.innerHTML = markup.match(/<section[\s\S]*<\/section>/)[0];
  window.pikaraokeConfig = { basePath: "/room" };
  window.socket = {};
  window.onPageSocket = (name, listener) => { events[name] = listener; };
  window.showNotification = vi.fn();
  vi.stubGlobal("fetch", vi.fn());
});
afterEach(() => vi.unstubAllGlobals());

async function open() {
  reply({ playlists: [list], singer: "Alice" });
  window.playlists.mount();
  await vi.waitFor(() => expect(find("#pl-lists button")).toBeTruthy());
  reply(detail);
  find("#pl-lists button").click();
  await vi.waitFor(() => expect(find("#pl-detail").hidden).toBe(false));
}

test("requires a singer login", async () => {
  reply({ error: "login" }, 401);
  window.playlists.mount();
  await vi.waitFor(() => expect(find("#pl-login").hidden).toBe(false));
  expect(find("#pl-library").hidden).toBe(true);
});

test("renders names as text, respects the base path and sends the previous order", async () => {
  await open();
  expect(find("#pl-name").textContent).toBe(list.name);
  expect(find("#pl-name b")).toBeNull();
  reply({ success: true });
  reply({ ...detail, songs: [...tracks].reverse() });
  find('[aria-label="Move down"]').click();
  expect(fetch.mock.calls[2][0]).toBe("/room/api/playlists/7/order");
  expect(JSON.parse(fetch.mock.calls[2][1].body)).toEqual({ previous: [2, 1], songs: [1, 2] });
  await vi.waitFor(() => expect(find("#pl-tracks .pl-label").textContent).toContain("Moon"));
});

test("revocation and downgrades remove controls without reloading", async () => {
  await open();
  reply({ ...detail, playlist: { ...list, role: "viewer" } });
  await events.playlists_changed();
  expect(find("#pl-manage").hidden).toBe(true);
  expect(find("#pl-import").hidden).toBe(true);
  expect(find('[aria-label="Remove song"]')).toBeNull();
  expect(find('[aria-label="Queue song"]')).toBeTruthy();
  reply({ error: "Gone" }, 404);
  reply({ playlists: [], singer: "Alice" });
  await events.playlists_changed();
  await vi.waitFor(() => expect(find("#pl-library").hidden).toBe(false));
  expect(find("#pl-detail").hidden).toBe(true);
});

test("Spotify export sends only selected artist and title metadata until confirmed", async () => {
  await open();
  const file = { text: async () => JSON.stringify({
    playlists: [{ name: "One", items: [
      { track: { trackName: 'A, "B"', artistName: "Band", trackUri: "ignored" } },
    ] }],
  }) };
  Object.defineProperty(find("#pl-file"), "files", { value: [{ ...file, name: "Playlist1.json" }] });
  reply({ matches: [{ track: "A", song_id: 2 }, { track: "Other", status: "Missing" }] });
  await find("#pl-file").onchange();
  await vi.waitFor(() => expect(find("#pl-confirm").hidden).toBe(false));
  expect(JSON.parse(fetch.mock.calls[2][1].body).text).toBe('Title,Artist\n"A, ""B""","Band"');
  expect(fetch).toHaveBeenCalledTimes(3);
  reply({added: 1, skipped: 0});
  reply(detail);
  find("#pl-confirm").click();
  expect(JSON.parse(fetch.mock.calls[3][1].body)).toEqual({ songs: [2] });
  await vi.waitFor(() => expect(find("#pl-confirm").hidden).toBe(true));
});

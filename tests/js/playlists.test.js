import { readFileSync } from "node:fs";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import "../../pikaraoke/static/js/playlists.js";

const markup = readFileSync("pikaraoke/templates/playlists.html", "utf8");
const find = selector => document.querySelector(selector);
const list = { name: "<b>Party</b>", id: 7, song_count: 2 };
const tracks = [{ status: "ready", entry_id: 2, label: "Sun" }, { status: "ready", entry_id: 1, label: "Moon" }];
const detail = { playlist: list, songs: tracks };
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

test("offers a retry for evicted videos and disables queue until ready", async () => {
  await open();
  const video = { entry_id: 8, label: "Test", status: "offline" };
  reply({ playlist: list, songs: [video] });
  await events.playlists_changed();
  expect(find("#pl-all").disabled).toBe(true);
  reply({ status: "pending" });
  reply({ playlist: list, songs: [{ ...video, status: "pending" }] });
  find('[aria-label="Download"]').click();
  expect(fetch.mock.calls.at(-1)[0]).toBe("/room/api/playlists/7/songs/8/download");
  await vi.waitFor(() => expect(find("#pl-tracks").textContent).toContain("Waiting for download"));
  expect(find('[aria-label="Download"]')).toBeNull();
});

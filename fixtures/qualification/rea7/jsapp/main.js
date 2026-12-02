const API = "http://127.0.0.1:8765";
function buildUrl(id) { const path = "/api/items/" + id; return API + path; }
async function loadItem(id) { const url = buildUrl(id); const res = await fetch(url); return res.json(); }
async function saveItem(item) { return fetch(API + "/api/items", { method: "POST", body: JSON.stringify(item) }); }
async function hidden() { return fetch(API + "/api/admin/stats"); }
module.exports = { loadItem, saveItem, hidden };

async function loadItem() { return (await fetch("http://127.0.0.1:8765/api/items/42")).json(); }
async function stats() { return fetch("http://127.0.0.1:8765/api/admin/stats"); }
module.exports = { loadItem, stats };

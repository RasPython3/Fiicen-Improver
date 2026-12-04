console.log("rush start");

window._WebSocket = WebSocket;
window.WebSocket = undefined;

console.log("WebSocket set to undefiend by rush script");
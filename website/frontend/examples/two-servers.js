/*
 * Website settings for when the API runs on its own server, on port 8080
 * (serve.py --port 8080 --cors-origins http://127.0.0.1:8000), and the
 * website is served from http://127.0.0.1:8000. Copy this file to
 * website/frontend/config.js.
 */

window.CKG_CONFIG = {
	// The API's full address on the other server.
	apiBase: "http://127.0.0.1:8080/api/v1",
};

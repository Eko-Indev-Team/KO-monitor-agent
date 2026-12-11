# Publishing the Vaidya demo at https://indev.eko.in/vaidya-demo  (for the server owner to review)

The demo is a separate container (`vaidya-demo`, 127.0.0.1:8217, own volume and password, invented data only).
It does not share code, data, port or secrets with the real dashboard (`csp-heartbeat-v2`).

1. In `~/vaidya-demo/demo.env` set:
       CSP_MONITOR_FORCE_HTTPS=1
       CSP_MONITOR_COOKIE_NAME=vaidya_demo_session
       CSP_MONITOR_COOKIE_PATH=/vaidya-demo
   (A different cookie name and path stop a demo login from replacing a real-dashboard login on the same domain.)
2. `cd ~/vaidya-demo && git pull && sudo docker compose up -d --build`
3. Paste `nginx-vaidya-demo.conf` into the indev.eko.in server block, then `sudo nginx -t && sudo systemctl reload nginx`.
4. Remove: delete the location blocks, reload nginx, `sudo docker compose down -v`.

The page is reachable by anyone with the link and protected only by the demo admin login. Share the link and password only
with the people in the meeting, and take it down afterwards.

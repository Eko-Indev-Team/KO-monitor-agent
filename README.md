# KO-monitor-agent

Self-contained demo of the Vaidya CSP device monitor with invented data only (no real CSP or customer data).

    cp demo.env.example demo.env   # set a random secret key and a demo admin password
    docker compose up -d --build   # serves on 127.0.0.1:8217

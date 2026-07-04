import sys

sys.stdout.reconfigure(encoding='utf-8')

from server import config
from server.app import create_app

app = create_app()

if __name__ == '__main__':
    print('Tharnthip Farm server')
    print(f'  backend : {config.STORE_BACKEND}')
    print(f'  local   : http://localhost:{config.PORT}/')
    print(f'  LAN     : http://<this-pc-ip>:{config.PORT}/  (find IP with: ipconfig)')
    print('Press Ctrl+C to stop\n')
    app.run(host=config.HOST, port=config.PORT, debug=False)

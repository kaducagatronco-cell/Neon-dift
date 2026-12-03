# Abra este arquivo no Pydroid 3. Não precisa de APK do jogo.
import os
os.environ['NEON_TOUCH'] = '1'
# Executar o jogo com o mesmo perfil e arquivos da versao Windows.
from main import Game

if __name__ == '__main__':
    Game().run()

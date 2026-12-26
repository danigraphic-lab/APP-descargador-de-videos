# Lanzador de la app: funciona desde cualquier carpeta (lo usan los accesos directos).
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
if here not in sys.path:
    sys.path.insert(0, here)

import descargador  # noqa: E402

descargador.main()

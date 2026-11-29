#!/bin/bash
# NemoClaw nativo via WSL2
# Execute dentro do Ubuntu após instalar WSL2

echo "Configurando NemoClaw nativo..."

# Instala dependências
sudo apt-get update -q
sudo apt-get install -y nodejs npm python3 python3-pip

# Instala NemoClaw
npm install -g nemoclaw 2>/dev/null || echo "NemoClaw via npm falhou, usando PathGuard V2"

# Cria link para projeto Windows
ln -sf /mnt/d/neuralclaw ~/neuralclaw

echo "✅ NemoClaw WSL2 pronto"
echo "Execute: openclaw start --sandbox wsl"

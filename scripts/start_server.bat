@echo off
cd /d "%~dp0.."
C:\Tools\llama.cpp\bin\llama-server.exe ^
  -m models\Bilge-9B-base-Q4_K_M.gguf ^
  -ngl 99 ^
  -c 6144 ^
  -np 1 ^
  -fa on ^
  --load-mode none ^
  --host 127.0.0.1 ^
  --port 8080
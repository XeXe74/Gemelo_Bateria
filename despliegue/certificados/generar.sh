#!/bin/sh
# Genera la autoridad de certificación propia del proyecto y los certificados de los dos buses MQTT (DEC-18).
# Se ejecuta en el contenedor «certificados» antes de arrancar los buses y guarda los ficheros en el volumen
# «certificados». Si ya existen, no hace nada, así que cada instalación tiene sus propios certificados y nunca
# pasan por el repositorio. Para renovarlos, se borra el volumen y se vuelve a arrancar el sistema.
set -e
cd /certificados
if [ -f ca.crt ] && [ -f bus-gemelo.crt ] && [ -f bus-activo.crt ]; then
  echo "Los certificados ya existen: no se generan de nuevo"
  exit 0
fi
openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 3650 -keyout ca.key -out ca.crt \
  -subj "/O=Gemelo digital de la bateria/CN=Autoridad de certificacion del gemelo"
# Cada bus: nombre del certificado y nombre del contenedor, que es el que comprueban los clientes.
for par in bus-gemelo:mosquitto bus-activo:bus-activo; do
  nombre=${par%%:*}
  host=${par#*:}
  openssl req -newkey rsa:2048 -nodes -sha256 -keyout "$nombre.key" -out "$nombre.csr" \
    -subj "/O=Gemelo digital de la bateria/CN=$host"
  printf 'subjectAltName=DNS:%s,DNS:localhost,IP:127.0.0.1\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n' "$host" > "$nombre.ext"
  openssl x509 -req -sha256 -days 825 -in "$nombre.csr" -CA ca.crt -CAkey ca.key -CAcreateserial \
    -out "$nombre.crt" -extfile "$nombre.ext"
  rm "$nombre.csr" "$nombre.ext"
done
# Los certificados son públicos; las claves privadas solo las lee root (los buses las copian al arrancar).
chmod 644 ca.crt bus-gemelo.crt bus-activo.crt
chmod 600 ca.key bus-gemelo.key bus-activo.key
echo "Certificados generados: autoridad propia y buses del gemelo y del activo"

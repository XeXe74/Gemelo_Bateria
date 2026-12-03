#!/bin/sh
# Crea el fichero de contraseñas a partir de USUARIOS («usuario:clave usuario:clave …»),
# que llega del fichero .env, copia el certificado del bus (CERTIFICADO, generado en el volumen
# «certificados») con permisos para el usuario de Mosquitto y arranca Mosquitto. Ni las contraseñas
# ni las claves privadas se guardan en el repositorio.
set -e
rm -f /mosquitto/passwd
for par in $USUARIOS; do
  mosquitto_passwd -b $( [ -f /mosquitto/passwd ] || echo -c ) /mosquitto/passwd "${par%%:*}" "${par#*:}"
done
chown mosquitto:mosquitto /mosquitto/passwd
chmod 0700 /mosquitto/passwd
mkdir -p /mosquitto/certs
cp /certificados/ca.crt /mosquitto/certs/ca.crt
cp "/certificados/$CERTIFICADO.crt" /mosquitto/certs/servidor.crt
cp "/certificados/$CERTIFICADO.key" /mosquitto/certs/servidor.key
chown -R mosquitto:mosquitto /mosquitto/certs
chmod 0600 /mosquitto/certs/servidor.key
exec /usr/sbin/mosquitto -c /mosquitto/config/mosquitto.conf

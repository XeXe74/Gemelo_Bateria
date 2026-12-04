# Panel (PAN): Node-RED, que sirve la aplicación web del panel y la une con el bus (DEC-24). El primer panel, con
# Node-RED Dashboard, se retiró (DEC-28). Contexto de construcción: raíz del repositorio.
FROM nodered/node-red:4.0.9
COPY servicios/nodered/settings.js /usr/src/node-red/ajustes/settings.js
COPY servicios/nodered/flows_cred.json /usr/src/node-red/ajustes/flows_cred.json
# Aplicación web del panel, con Three.js en app/lib (sin descargas al construir la imagen)
COPY servicios/nodered/app /usr/src/node-red/app

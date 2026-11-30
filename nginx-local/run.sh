# Since this container uses port 443 (privileged port) it must be run as root
sudo podman run -d --name nginx-local \
  --network=host \
  --restart on-failure:5 \
  -v $(pwd)/conf.d:/etc/nginx/conf.d \
  -v $(pwd)/certs:/etc/nginx/certs:ro \
  docker.io/library/nginx:alpine

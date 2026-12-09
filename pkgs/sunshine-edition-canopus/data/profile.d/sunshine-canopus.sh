# Sunshine OS, Canopus edition: build.sh and make-iso.sh keep their downloads in $SUNSHINE_CACHE (default: ./cache of the checkout).
# Point them at the shared cache when it exists and you can write there. Your own SUNSHINE_CACHE always wins.
if [ -z "${SUNSHINE_CACHE:-}" ] && [ -w /var/cache/sunshine-canopus/pacman ]; then
  export SUNSHINE_CACHE=/var/cache/sunshine-canopus
fi

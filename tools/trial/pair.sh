n=$1; url=$2
for v in ${VERSIONS:-0.3.1 0.3.3}; do
  for try in 1 2; do FW=$v timeout 180 .venv/bin/python .private/trial/form.py "$url" "$n-$v" --fake > .private/trial/fake/$n-$v.log 2>&1 && break; done
  echo "$n $v try$try $(grep -c ^BLANK .private/trial/fake/$n-$v.log)"
done

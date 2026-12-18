#!/usr/bin/env bash
# live_server.py: the page's messages reach `wait`, replies reach the thread,
# and a request from another origin is refused.
source "$(dirname "$0")/../lib.sh"

L="$SKILLS/ui-code-review/scripts/live_server.py"
work="$(mktemp -d)"

python3 "$L" serve tests/fixtures/review.json --dir "$work" >/dev/null 2>&1 &
srv=$!
trap 'kill $srv 2>/dev/null' EXIT
for _ in $(seq 20); do [[ -s "$work/serve.url" ]] && break; sleep 0.2; done
url="$(cat "$work/serve.url" 2>/dev/null)"
[[ -n "$url" ]] || { _notok "server starts" "no serve.url"; summary; exit 1; }

say() { curl -s -o /dev/null -w '%{http_code}' -X POST "$url/say" \
          -H 'Content-Type: application/json' -H "Origin: ${3:-${url%/}}" -d "$1"; }

contains "serves the page in live mode" "$(curl -s "$url")" "const LIVE"
expect "an unknown GET path is a 404" "$(curl -s -o /dev/null -w '%{http_code}' "${url}nope")" 404
expect "the page is also served at /index.html" "$(curl -s -o /dev/null -w '%{http_code}' "${url}index.html")" 200
expect "an oversized body is refused with 413" \
  "$(head -c 70000 /dev/zero | tr '\0' a | curl -s -o /dev/null -w '%{http_code}' -X POST "$url/say" \
     -H 'Content-Type: application/json' -H "Origin: ${url%/}" --data-binary @-)" 413
expect "accepts a message from the page" "$(say '{"key":"c1:F0","ctx":"finding","text":"why?"}')" 204
expect "refuses a foreign origin" "$(say '{"key":"a","text":"x"}' x http://evil.test)" 403
expect "refuses a non-JSON body" \
  "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$url/say" -H 'Content-Type: text/plain' -d '{}')" 415

expect "refuses an accept for a finding with no fix" \
  "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$url/accept" -H 'Content-Type: application/json' \
     -H "Origin: ${url%/}" -d '{"key":"c1:F9"}')" 400
expect "accepts a suggested fix" \
  "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$url/accept" -H 'Content-Type: application/json' \
     -H "Origin: ${url%/}" -d '{"key":"c1:F0"}')" 204
expect "the suggestion sent unchanged counts as an accept" \
  "$(say '{"key":"c1:F0","ctx":"finding","text":"Apply the suggested fix: FIND_FIX"}')" 204
expect "an edited suggestion is only a message" \
  "$(say '{"key":"c1:F0","ctx":"finding","text":"Apply the suggested fix: FIND_FIX, but also x"}')" 204
got="$(python3 "$L" wait --dir "$work" --timeout 5)"
contains "wait prints the reviewer's message" "$got" "why?"
contains "wait prints the accepted fix from the state file" "$got" "FIND_FIX"
contains "the edited suggestion arrived as a plain message" "$got" "[thread c1:F0 | finding] Apply the suggested fix: FIND_FIX, but also x"
contains "the unchanged suggestion arrived as an accept" "$got" "[accept fix | thread c1:F0]"
contains "state reports the message pending" "$(curl -s "$url/state")" '"busy": true'
expect "a second message while Claude works is accepted" \
  "$(say '{"key":"c1:F0","ctx":"finding","text":"and also?"}')" 204
contains "a second message does not clear the busy flag" "$(curl -s "$url/state")" '"busy": true'
python3 "$L" wait --dir "$work" --timeout 3 >/dev/null
contains "the busy flag holds until a reply" "$(curl -s "$url/state")" '"busy": true'

echo "Because." > "$work/ans.md"
python3 "$L" reply --dir "$work" --key c1:F0 --file "$work/ans.md" >/dev/null
contains "reply lands in the thread" "$(curl -s "$url/threads")" '"who": "claude"'
contains "reply clears pending" "$(curl -s "$url/state")" '"busy": false'

contains "the page is served with a nonce-only script policy" \
  "$(curl -s -D - -o /dev/null "$url")" "script-src 'nonce-"

# Claude proposes an action; nothing reaches it until the reviewer confirms.
echo "Post a comment on the PR saying X." > "$work/prop.md"
pid="$(python3 "$L" reply --dir "$work" --key c1 --file "$work/prop.md" --propose "Post a PR comment" | awk '{print $2}')"
contains "a proposal shows as pending" "$(curl -s "$url/threads")" '"status": "pending"'
act() { curl -s -o /dev/null -w '%{http_code}' -X POST "$url/$1" -H 'Content-Type: application/json' \
          -H "Origin: ${url%/}" -d "{\"key\":\"c1\",\"id\":\"$2\"}"; }
expect "confirming a proposal succeeds" "$(act confirm "$pid")" 204
expect "a proposal cannot be confirmed twice" "$(act confirm "$pid")" 409
expect "an unknown proposal is refused" "$(act confirm p0)" 404
got="$(python3 "$L" wait --dir "$work" --timeout 5)"
contains "the confirmation carries Claude's own summary" "$got" "Post a comment on the PR saying X."
echo "Approve the PR." > "$work/prop2.md"
pid2="$(python3 "$L" reply --dir "$work" --key c1 --file "$work/prop2.md" --propose "Approve" | awk '{print $2}')"
expect "cancelling a proposal succeeds" "$(act cancel "$pid2")" 204
contains "a cancelled proposal shows as cancelled" "$(curl -s "$url/threads")" '"status": "cancelled"'
python3 "$L" wait --dir "$work" --timeout 1 >/dev/null 2>&1
expect "cancelling tells Claude nothing" "$?" 3

# A half-written inbox line must not kill the listener.
torn="$(mktemp -d)"
printf '{"seq": 1, "text": "hello"}\n{"seq": 2, "te' > "$torn/inbox.jsonl"
contains "wait skips a torn inbox line" "$(python3 "$L" wait --dir "$torn" --timeout 3 2>&1)" "hello"

summary

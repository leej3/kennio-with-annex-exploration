#!/usr/bin/python3
"""Sign Safari in to the enrolled Forge hub and open a page there."""
import argparse
import json
from pathlib import Path
import subprocess
from urllib.parse import parse_qsl, quote, unquote, urlsplit, urlunsplit


FORGE = Path.home() / ".local/bin/kenn-forge"
OPEN_IN_SAFARI = """ObjC.import('AppKit')
const workspace = $.NSWorkspace.sharedWorkspace
const safari = workspace.URLForApplicationWithBundleIdentifier('com.apple.Safari')
const data = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile
const text = $.NSString.alloc.initWithDataEncoding(data, $.NSUTF8StringEncoding)
const urls = $.NSArray.arrayWithObject($.NSURL.URLWithString(text))
if (safari.isNil()) throw Error('Cannot find Safari')
let completed = false
let opened = false
workspace.openURLsWithApplicationAtURLConfigurationCompletionHandler(
    urls, safari, $.NSWorkspaceOpenConfiguration.configuration, (app, error) => {
        opened = app != null && !app.isNil()
        completed = true
    })
const deadline = Date.now() + 15000
while (!completed && Date.now() < deadline) {
    $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(0.05))
}
if (!opened) throw Error('Cannot open Safari')
"""


def api(method, path, body=None):
    command = [FORGE, "api", method, path]
    if body is not None:
        command.extend(["--data", "@-"])
    result = subprocess.run(command, input=json.dumps(body) if body is not None else None,
                            text=True, capture_output=True)
    if result.returncode:
        raise ValueError("The Mac Forge could not complete the request. Check its fleet connection.")
    return json.loads(result.stdout)


def page_reference(address, origin):
    if any(ord(c) < 32 or ord(c) == 127 for c in address) or "\\" in address:
        raise ValueError("Supply a clean Forge page URL or a path starting with one slash.")
    page = urlsplit(address)
    if not address.startswith("/") and (page.scheme, page.netloc) != ("https", origin):
        raise ValueError("The requested page must belong to the enrolled Forge hub.")
    if address.startswith("//"):
        raise ValueError("Supply a hub page path starting with one slash.")
    path = page.path or "/"
    decoded = unquote(path)
    if (not decoded.startswith("/") or decoded.startswith("//") or "\\" in decoded
            or ".." in decoded.split("/") or decoded.split("/")[1] in {"api", "ws"}
            or any(ord(c) < 32 or ord(c) == 127 for c in decoded)):
        raise ValueError("Supply a Forge web page path.")
    if any(name in {"auth_token", "login_ticket"} for name, _ in parse_qsl(page.query, keep_blank_values=True)):
        raise ValueError("Supply the ordinary page URL after signing in.")
    return page._replace(scheme="", netloc="", path=path)


def sign_in(address):
    snapshot = api("GET", "/snapshot?include_peers=true")
    hubs = [h for h in snapshot["hosts"] if h.get("kind") == "remote" and h.get("federationRole") == "hub"]
    if len(hubs) != 1:
        raise ValueError("The Mac Forge must be enrolled with one hub.")
    hub = hubs[0]
    origin = urlsplit(hub["baseURL"])
    if (origin.scheme != "https" or not origin.hostname or origin.username is not None
            or origin.path not in {"", "/"} or origin.query or origin.fragment):
        raise ValueError("The enrolled hub must have an HTTPS origin.")
    page = page_reference(address, origin.netloc)
    route = "/fleet/hosts/" + quote(hub["nodeID"], safe="") + "/browser-login"
    response = api("POST", route, {"path": page._replace(fragment="").geturl()})
    handoff = urlsplit(response["url"])
    fields = parse_qsl(handoff.query, keep_blank_values=True)
    tickets = [v for k, v in fields if k == "login_ticket"]
    remaining = [(k, v) for k, v in fields if k != "login_ticket"]
    if ((handoff.scheme, handoff.netloc) != (origin.scheme, origin.netloc)
            or unquote(handoff.path) != unquote(page.path) or handoff.fragment
            or len(tickets) != 1 or not tickets[0]
            or remaining != parse_qsl(page.query, keep_blank_values=True)):
        raise ValueError("Forge returned an unexpected sign-in destination.")
    # A browser preserves the original fragment across Forge's ticket redemption redirect.
    return urlunsplit(handoff._replace(fragment=page.fragment))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page", nargs="?", default="/", help="Forge hub page URL or /path (default: /)")
    args = parser.parse_args()
    try:
        url = sign_in(args.page)
        # Provide the single-use URL to Launch Services over stdin, outside command arguments.
        subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", OPEN_IN_SAFARI],
                       input=url, text=True, check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        parser.exit(1, "Could not open the Forge page in Safari.\n")
    except (OSError, KeyError, TypeError, json.JSONDecodeError):
        parser.exit(1, "Could not read the local Forge fleet or its sign-in response.\n")
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()

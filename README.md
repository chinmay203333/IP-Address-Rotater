# tor-rotate: change your Tor Browser exit IP automatically

This Windows tool changes the exit IP of the Tor Browser you already have. It
sends a new-circuit signal every 2.5 minutes and checks the new IP through
Tor Browser. It doesn't change any Tor Browser file, start a second Tor, or
chain another proxy. It avoids repeating a recent exit IP.

It can run automatically: once installed, it starts at each logon and waits
quietly until Tor Browser is open.

## What you need

- Windows 10 or 11.
- Tor Browser installed (the normal install from torproject.org).
- Python 3.9 or newer from python.org. During install, tick
  **"Add python.exe to PATH"**.

## Install (once per computer)

1. Unzip the `tor-rotate` folder somewhere permanent, such as the Desktop.
   Don't run it from inside the zip. Moving the folder later means running
   the install again.
2. Double-click **`install_autostart.bat`**.
   - It installs the two Python libraries it needs.
   - It creates the scheduled task `TorRotate`, which runs at each logon.
   - It starts the task right away.
3. Wait for "Installed." and press a key to close the window.

That's all. Open Tor Browser whenever you like.

## Check that it works

- Open `rotate.log` in the `tor-rotate` folder. A healthy run looks like:
  ```
  connected to Tor Browser control port
  2026-11-19 02:48:47 | 204.8.96.189 | IsTor=True
  ```
- A line saying `Tor Browser not reachable ... Retrying` just means Tor
  Browser isn't open yet. The tool keeps retrying and connects when it opens.
- If the log shows `IsTor=False` or never shows a rotation, check that Tor
  Browser has finished connecting.

## Run it by hand (optional)

Double-click **`run.bat`** to run it in a window, or open a Command Prompt in
the folder and run:

```
python tor_rotate.py 150
```

The number is the interval in seconds (minimum 15, default 120). Press
Ctrl+C to stop.

If Tor Browser is in an unusual folder, point the tool at it:

```
python tor_rotate.py 150 --tb-dir "D:\Apps\Tor Browser"
```

## Stop, restart, or remove

- **Stop until next logon:** `schtasks /End /TN TorRotate`
- **Start now:** `schtasks /Run /TN TorRotate`
- **Turn off permanently:** open Task Scheduler (`taskschd.msc`), right-click
  **TorRotate**, and choose **Disable**.
- **Remove completely:** `schtasks /Delete /TN TorRotate /F`, then delete the
  `tor-rotate` folder.

## Good to know

- **Tabs that are already open keep their old connection** until they
  reload. New connections get the new exit. To force a change right away in
  Tor Browser, use the menu (≡) > **New Identity**, or open the site
  information menu in the address bar and choose **New Circuit for this
  Site**. (Keyboard shortcuts for these are not confirmed in official docs.)
- **Repeat IPs are avoided:** a rotation tries again if the new IP was used in
  the last 50 rotations, up to 6 attempts. A repeat can still happen, but it's
  rare.
- **The log stores every exit IP.** Delete `rotate.log` if you don't want
  that history kept.
- The tool only changes the circuit. It doesn't hide you from websites that
  log in to your account.

## Files

- `install_autostart.bat` / `install_autostart.ps1`: installs the logon task.
- `tor_rotate.py`: the program.
- `tor_rotate_task.template.xml`: the task definition the installer fills in.
- `run.bat`: runs the program in a window.
- `requirements.txt`: the Python libraries (`stem`, `requests[socks]`).
- `test_tor_rotate.py`: unit tests (`python -m unittest test_tor_rotate`).
- `rotate.log`: created when the tool runs.

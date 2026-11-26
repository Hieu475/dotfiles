# dotfiles: i3 trên Ubuntu 24.04

Cấu hình i3 tối giản: tự chia ô (autotiling), gom tab, thanh bar i3blocks bấm được, hai màn hình, gõ tiếng Việt (ibus Bamboo).

## Thành phần

| Thư mục | Nội dung |
|---|---|
| `.config/i3/` | Config i3 tách file (`workspaces`, `appearance`, `rules`, `keybindings`, `autostart`) và các script |
| `.config/i3blocks/` | Thanh bar: mỗi mục là một script, bấm / bấm phải / lăn chuột |
| `.config/rofi`, `picom`, `qt5ct` | Launcher, compositor, giao diện tối cho Qt |
| `.config/xfce4/.../xfce4-power-manager.xml` | Quản lý pin và nguồn (không hiện icon khay, bar đã có mục pin) |
| `.config/autostart/` | Giữ `picom`, `autorandr` không chạy trong GNOME |
| `.local/bin/`, `sessions/` | Launcher và mục đăng nhập của phiên i3 riêng |

## Gói cần cài

```sh
sudo apt install i3 i3lock i3blocks xss-lock rofi picom autorandr python3-i3ipc \
  policykit-1-gnome pavucontrol network-manager network-manager-gnome xfce4-power-manager \
  xfce4-notifyd xfconf qt5ct flameshot copyq thunar ibus-bamboo btop \
  brightnessctl xinput zenity libnotify-bin x11-utils x11-xserver-utils pulseaudio-utils libglib2.0-bin
```

| Gói | Script dùng để làm gì |
|---|---|
| `x11-xserver-utils` | `xrandr`, `xset`, `xsetroot` (màn hình, hẹn giờ khóa, nền) |
| `x11-utils` | `xkill` (đóng cưỡng bức) |
| `xinput` | cấu hình touchpad |
| `pulseaudio-utils` | `pactl` (âm lượng) |
| `libnotify-bin` | `notify-send` |
| `zenity` | lịch khi bấm đồng hồ trên bar |

Ngoài ra cần: Ghostty, Brave, font **JetBrainsMono Nerd Font**.

## Kiểm tra trước khi dùng

```sh
./check.sh              # tĩnh: cú pháp, script được gọi, import Python, chương trình chạy trùng (hỏi dex)
./check.sh --runtime    # thêm: daemon chạy trùng / thiếu trong phiên i3 đang mở
./tests/run.sh          # thử quản lý cửa sổ với cửa sổ thật, trong X ảo riêng (cần xvfb, xterm)
```

`tests/run.sh` không đụng tới phiên đang dùng. Không kiểm tra được: phím bấm thật, lệnh viết sau `bindsym`,
giao diện (picom, bar).

GitHub Actions (`.github/workflows/check.yml`) chạy `check.sh` và `tests/run.sh` mỗi lần push và mỗi pull request.

## Đo hiệu năng

Chạy trong phiên i3, mở cùng một bộ ứng dụng ở cả hai lần:

```sh
./bench.py --save before.json     # 3 lượt, mỗi lượt 20 giây
# đổi config, đăng nhập lại
./bench.py --save after.json
./bench.py --compare before.json after.json
```

- PSS chia bộ nhớ dùng chung cho các tiến trình nên cộng được. RSS đếm trùng, tổng sẽ cao hơn thật.
  Tiến trình không đọc được PSS (ví dụ Xorg) hiện `-` và không nằm trong tổng PSS.
- CPU ghi theo % của **một nhân** và % của **cả máy**.
- Kết quả là trung vị của 3 lượt. Chênh lệch quá nhỏ hoặc các lượt chồng lấn nhau không được coi là cải thiện.

## Tách i3 và GNOME

| | Cách làm |
|---|---|
| Phiên đăng nhập | Mục **i3 (Isolated)** chạy `.local/bin/start-i3-session`. Biến cho Qt và GTK chỉ đặt ở đây |
| Chương trình tự chạy | i3 **không dùng `dex`**: `.config/i3/autostart` liệt kê rõ từng thứ |
| `picom`, `autorandr` | File trong `.config/autostart/` giữ nguyên lệnh và thêm `OnlyShowIn=i3;` nên GNOME không chạy |
| Cắm/rút màn hình | `hotplug-watch.sh` (chỉ trong i3), thay dịch vụ `autorandr` chạy toàn hệ thống |
| Đăng xuất i3 | `session-cleanup.sh` chỉ dừng tiện ích của phiên đó; tmux, job đang chạy không bị động tới |

Cài mục đăng nhập và tắt dịch vụ `autorandr` toàn hệ thống (cần sudo, hãy đọc script trước):

```sh
./tools/install-session.sh
```

Dùng chung có chủ ý: kernel, D-Bus, NetworkManager, PipeWire, keyring, dconf (`gsettings`), `~/.config`
và hồ sơ trình duyệt. Chương trình được khởi động qua D-Bus/systemd không nhận biến môi trường của i3.

Kiểm tra (chạy một lần trong i3, một lần trong GNOME):

```sh
./check.sh --runtime
```

`exec_always` chạy khi khởi động và khi *restart* i3 (`Super + Shift + r`), không chạy khi *reload*.

## Autotiling và chia thủ công

`Super + v` (chia dọc) và `Super + Ctrl + h` (chia ngang) được giữ cho cửa sổ đó tới khi cửa sổ
tiếp theo mở ra cạnh nó. Lựa chọn bị hủy nếu cửa sổ đó được chuyển sang khung hoặc workspace khác,
vào scratchpad, chuyển thành nổi hoặc nằm trong khung tab.
Cửa sổ nổi (hộp thoại, popup) mở ra không làm mất lựa chọn; đổi tên workspace cũng vậy.

## CopyQ

Giới hạn lịch sử clipboard (chạy khi CopyQ đang mở; các mục vượt quá giới hạn sẽ bị xóa):

```sh
copyq config maxitems 100
```

## Cài đặt

Sao lưu config cũ trước, rồi chép vào thư mục home:

```sh
cp -a --backup=numbered .config .local ~/
./tools/install-session.sh
```

Thông báo tự đóng sau 10 giây, kể cả thông báo "không bao giờ hết hạn":

```sh
xfconf-query -c xfce4-notifyd -p /expire-timeout-enabled -n -t bool -s true
xfconf-query -c xfce4-notifyd -p /expire-timeout -n -t int -s 10
xfconf-query -c xfce4-notifyd -p /expire-timeout-allow-override -n -t bool -s false
```

Phím độ sáng cần quyền nhóm `video` (đăng nhập lại sau khi chạy):

```sh
sudo usermod -aG video "$USER"
```

## Cần chỉnh theo máy

- Tên màn hình laptop được nhận theo mẫu `eDP*`; màn hình ngoài tự nhận.
- Font, tên card mạng, pin (`BAT*`) được script tự tìm.
- Phím `Super + /` mở bảng phím tắt (`.config/i3/cheatsheet.txt`).

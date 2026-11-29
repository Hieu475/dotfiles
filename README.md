# dotfiles: i3 trên Ubuntu 24.04

Cấu hình i3 tối giản: tự chia ô (autotiling), gom tab, thanh bar polybar kiểu macOS, vuốt 3 ngón, hai màn hình, gõ tiếng Việt (ibus Bamboo).

## Thành phần

| Thư mục | Nội dung |
|---|---|
| `.config/i3/` | Config i3 tách file (`workspaces`, `appearance`, `rules`, `keybindings`, `autostart`) và các script |
| `.config/polybar/` | Thanh bar kiểu macOS, mặc định ẩn: giữ `Super` để hiện, `Super + Shift + b` để ghim. Nếu polybar lỗi sẽ có thông báo, bấm `Super + Shift + c` để mở lại |
| `.config/rofi`, `picom`, `qt5ct` | Launcher, compositor, giao diện tối cho Qt |
| `.config/xfce4/.../xfce4-power-manager.xml` | Quản lý pin và nguồn (không hiện icon khay, bar đã có mục pin) |
| `.config/autostart/` | Giữ `picom` không chạy trong GNOME |
| `.local/bin/`, `sessions/` | Launcher và mục đăng nhập của phiên i3 riêng |

## Gói cần cài

```sh
sudo apt install i3 i3lock polybar fonts-inter feh libinput-tools xss-lock rofi picom python3-i3ipc python3-pil \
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
./tests/run.sh          # thử quản lý cửa sổ và thanh bar thật, trong X ảo riêng (cần xvfb, xterm, polybar)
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
| `picom` | File trong `.config/autostart/` giữ nguyên lệnh và thêm `OnlyShowIn=i3;` nên GNOME không chạy |
| Màn hình | `monitor-setup.sh`: laptop là màn hình chính, màn hình ngoài bên trái/phải (`Super + Shift + m` lật, `Super + Ctrl + m` áp dụng lại sau khi cắm) |
| Đăng xuất i3 | `session-cleanup.sh` chỉ dừng tiện ích của phiên đó; tmux, job đang chạy không bị động tới |

Cài mục đăng nhập (cần sudo, hãy đọc script trước):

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

## Autotiling

Cửa sổ mới tự chia theo hình dạng cửa sổ đang chọn. `Super + v` / `Super + Ctrl + h` ép hướng chia,
nhưng autotiling có thể đổi lại ở lần chuyển focus sau. Muốn bố cục cố định thì dùng tab (`Super + t`).

## Xem tổng quan cửa sổ và vuốt 3 ngón

`Super + Shift + Tab` hoặc vuốt 3 ngón lên mở lưới cửa sổ. Chụp màn hình có thể làm khựng, nên sau khi
có thay đổi, ảnh chỉ được chụp khi đã ngừng phím và chuột 2,5 giây (không chụp định kỳ), và khi mở lưới.
Ảnh của cửa sổ đang ẩn vì thế có thể cũ, hoặc chưa có nếu rời nó quá nhanh.
Tắt ảnh (lưới chỉ còn icon, daemon chụp ảnh tự thoát): `touch ~/.config/i3/no-window-pictures`
rồi bấm `Super + Shift + r`.

Daemon chỉ mở thiết bị touchpad. Vuốt 3 ngón cần quyền đọc `/dev/input`. Quyền này cho mọi chương trình chạy dưới user của bạn
đọc được cả phím gõ. Cấp quyền rồi đăng nhập lại:

```sh
sudo usermod -aG input "$USER"
```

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
- Màn hình ngoài chạy tần số mặc định của nó. Muốn cao hơn (nếu màn hỗ trợ ở độ phân giải mặc định):
  `echo 120 > ~/.config/i3/monitor-rate` rồi `Super + Ctrl + m`. Xóa file để quay về mặc định.
- `picom.conf` đặt `use-damage = true`. Nếu cửa sổ nhấp nháy, để lại vệt hoặc đứng hình, đổi thành `false`.
- Font, tên card mạng, pin (`BAT*`) được script tự tìm.
- Phím `Super + /` mở bảng phím tắt (`.config/i3/cheatsheet.txt`).

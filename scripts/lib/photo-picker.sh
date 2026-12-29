#!/usr/bin/env bash

photo_guess_preset() {
    local filename="${1,,}"
    case "$filename" in
        *tokyo*|*shinjuku*|*shibuya*|*shinanomachi*|*yoyogi*|*city*|*nightscape*) printf '%s' tokyo ;;
        *sky*|*cloud*|*kataware*|*sunset*|*twilight*|*dusk*|*comet*|*tiamat*|*star*) printf '%s' sky ;;
        *) printf '%s' tokyo ;;
    esac
}

photo_scene_label() {
    local preset="$1"
    local filename="${2,,}"
    case "$filename" in
        *tokyo*|*shinjuku*|*shibuya*|*shinanomachi*|*yoyogi*|*city*|*nightscape*)
            printf '%s' "TOKYO — city at dusk"
            ;;
        *comet*|*tiamat*) printf '%s' "TIAMAT — the comet" ;;
        *sky*|*cloud*|*kataware*|*sunset*|*twilight*|*dusk*|*star*)
            printf '%s' "KATAWAREDOKI — twilight sky"
            ;;
        *)
            if [[ "$preset" == "sky" ]]; then
                printf '%s' "YOUR NAME — sky scene"
            else
                printf '%s' "YOUR NAME — cinematic still"
            fi
            ;;
    esac
}

photo_render_kitty() {
    local image="$1" magick_bin="$2" columns="$3" rows="$4" gravity="$5"
    local temp encoded chunk offset=0 chunk_size=2048 image_id
    image_id=$(( $$ % 2147483647 + 1 ))
    temp="$(mktemp --suffix=.png)" || return 1
    "$magick_bin" "$image" -auto-orient -filter Lanczos -resize '1920x1080^' -gravity "$gravity" \
        -extent 1920x1080 -strip "PNG24:${temp}" 2>/dev/null || { rm -f "$temp"; return 1; }
    encoded="$(base64 -w0 "$temp")"
    rm -f "$temp"

    printf '\033_Ga=d,d=i,i=%d,q=2\033\\' "$image_id"
    while ((offset < ${#encoded})); do
        chunk="${encoded:offset:chunk_size}"
        offset=$((offset + ${#chunk}))
        if ((offset == ${#chunk})); then
            printf '\033_Ga=t,f=100,t=d,s=1920,v=1080,i=%d,q=2,m=1;%s\033\\' \
                "$image_id" "$chunk"
        else
            printf '\033_Gm=1;%s\033\\' "$chunk"
        fi
    done
    printf '\033_Gm=0;\033\\'
    printf '\033_Ga=p,i=%d,c=%d,r=%d,q=2\033\\' "$image_id" "$columns" "$rows"
}

photo_supports_kitty_graphics() {
    [[ -n "${KITTY_WINDOW_ID:-}" ||
        "${TERM:-}" == *kitty* ||
        "${TERM:-}" == *ghostty* ||
        "${TERM_PROGRAM:-}" == "ghostty" ]]
}

photo_render_iterm() {
    local image="$1" magick_bin="$2" columns="$3" rows="$4" gravity="$5"
    local temp encoded
    temp="$(mktemp --suffix=.png)" || return 1
    "$magick_bin" "$image" -auto-orient -filter Lanczos -resize '1920x1080^' -gravity "$gravity" \
        -extent 1920x1080 -strip "PNG24:${temp}" 2>/dev/null || { rm -f "$temp"; return 1; }
    encoded="$(base64 -w0 "$temp")"
    printf '\033]1337;File=inline=1;width=%d;height=%d:;%s\a' "$columns" "$rows" "$encoded"
    rm -f "$temp"
}

photo_prepare_terminal_image() {
    local image="$1" magick_bin="$2" gravity="$3" temp
    temp="$(mktemp --suffix=.png)" || return 1
    if ! "$magick_bin" "$image" -auto-orient -filter Lanczos -resize '1920x1080^' -gravity "$gravity" \
        -extent 1920x1080 -strip "PNG24:${temp}" 2>/dev/null; then
        rm -f "$temp"
        return 1
    fi
    printf '%s\n' "$temp"
}

photo_terminal_size() {
    local columns="${COLUMNS:-80}" lines="${LINES:-24}" detected_columns detected_lines
    if read -r detected_lines detected_columns < <(stty size 2>/dev/null); then
        [[ "$detected_columns" =~ ^[0-9]+$ ]] && columns="$detected_columns"
        [[ "$detected_lines" =~ ^[0-9]+$ ]] && lines="$detected_lines"
    fi
    [[ "$columns" =~ ^[0-9]+$ ]] || columns=80
    [[ "$lines" =~ ^[0-9]+$ ]] || lines=24

    local max_columns=$((columns - 4))
    local max_rows=$((lines - 10))
    ((max_columns > 100)) && max_columns=100
    ((max_rows > 30)) && max_rows=30
    ((max_columns < 16)) && max_columns=16
    ((max_rows < 8)) && max_rows=8

    # Terminal cells are roughly twice as tall as they are wide.
    local rows_from_width=$((max_columns * 9 / 32))
    if ((rows_from_width < max_rows)); then
        max_rows="$rows_from_width"
    else
        max_columns=$((max_rows * 32 / 9))
    fi
    ((max_columns >= 16)) || max_columns=16
    ((max_rows >= 8)) || max_rows=8
    printf '%d %d\n' "$max_columns" "$max_rows"
}

photo_show_thumbnail() {
    local image="$1"
    local magick_bin="$2"
    local crop_gravity="${3:-center}"
    case "$crop_gravity" in
        center) crop_gravity=center ;;
        left) crop_gravity=west ;;
        right) crop_gravity=east ;;
        top) crop_gravity=north ;;
        bottom) crop_gravity=south ;;
        *) die "Invalid image crop setting '${crop_gravity}'." ;;
    esac
    local display_columns display_rows
    read -r display_columns display_rows < <(photo_terminal_size)
    local thumbnail_width="$display_columns"
    local thumbnail_height=$((thumbnail_width * 9 / 16))
    ((thumbnail_height % 2 == 0)) || thumbnail_height=$((thumbnail_height + 1))
    local use_truecolor=0

    if [[ ! -t 1 || -z "$magick_bin" ]]; then
        return 0
    fi

    if [[ "${COLORTERM:-}" == "truecolor" || "${COLORTERM:-}" == "24bit" ]]; then
        use_truecolor=1
    elif [[ "${TERM:-}" =~ ^(xterm-256color|screen-256color|tmux-256color|alacritty|wezterm|foot|kitty|xterm-kitty|rxvt-unicode-256color)$ ]]; then
        use_truecolor=1
    fi

    # Prefer pixel-based terminal protocols before character-cell renderers.
    if photo_supports_kitty_graphics; then
        if photo_render_kitty "$image" "$magick_bin" "$display_columns" "$display_rows" "$crop_gravity"; then
            printf '\033[0m\n'
            return 0
        fi
    fi

    if [[ "${TERM:-}" == *sixel* || -n "${SIXEL_SUPPORT:-}" ]] && command -v chafa >/dev/null 2>&1; then
        local prepared_image
        if prepared_image="$(photo_prepare_terminal_image "$image" "$magick_bin" "$crop_gravity")"; then
            if chafa --format=sixels --size "${display_columns}x${display_rows}" "$prepared_image"; then
                rm -f "$prepared_image"
                printf '\033[0m\n'
                return 0
            fi
            rm -f "$prepared_image"
        fi
    fi

    if [[ "${TERM_PROGRAM:-}" == "iTerm.app" || "${LC_TERMINAL:-}" == "iTerm2" ]]; then
        if photo_render_iterm "$image" "$magick_bin" "$display_columns" "$display_rows" "$crop_gravity"; then
            printf '\033[0m\n'
            return 0
        fi
    fi

    if command -v chafa >/dev/null 2>&1; then
        local prepared_image
        if prepared_image="$(photo_prepare_terminal_image "$image" "$magick_bin" "$crop_gravity")"; then
            if chafa --format=symbols --size "${display_columns}x${display_rows}" --colors=full "$prepared_image"; then
                rm -f "$prepared_image"
                printf '\033[0m\n'
                return 0
            fi
            rm -f "$prepared_image"
        fi
    fi

    if command -v viu >/dev/null 2>&1; then
        local prepared_image
        if prepared_image="$(photo_prepare_terminal_image "$image" "$magick_bin" "$crop_gravity")"; then
            if viu -w "$display_columns" -h "$display_rows" "$prepared_image"; then
                rm -f "$prepared_image"
                printf '\033[0m\n'
                return 0
            fi
            rm -f "$prepared_image"
        fi
    fi

    if ! "$magick_bin" "$image" -auto-orient -filter Lanczos \
        -resize "${thumbnail_width}x${thumbnail_height}^" \
        -gravity "$crop_gravity" -extent "${thumbnail_width}x${thumbnail_height}" \
        -depth 8 txt:- 2>/dev/null |
        awk -v width="$thumbnail_width" -v truecolor="$use_truecolor" '
            NR == 1 { next }
            {
                split($0, pixel, ": ")
                split(pixel[1], coord, ",")
                gsub(/[()]/, "", pixel[2])
                split(pixel[2], rgb, ",")
                gsub(/[^0-9].*/, "", rgb[3])
                x = coord[1] + 0
                y = coord[2] + 0
                red[x, y] = rgb[1]
                green[x, y] = rgb[2]
                blue[x, y] = rgb[3]
                if (x == width - 1 && y % 2 == 1) {
                    for (col = 0; col < width; col++) {
                        if (truecolor) {
                            printf "\033[38;2;%d;%d;%dm\033[48;2;%d;%d;%dm▀",
                                red[col, y - 1], green[col, y - 1], blue[col, y - 1],
                                red[col, y], green[col, y], blue[col, y]
                        } else {
                            top = 16 + 36 * int(red[col, y - 1] / 51 + 0.5) \
                                + 6 * int(green[col, y - 1] / 51 + 0.5) \
                                + int(blue[col, y - 1] / 51 + 0.5)
                            bottom = 16 + 36 * int(red[col, y] / 51 + 0.5) \
                                + 6 * int(green[col, y] / 51 + 0.5) \
                                + int(blue[col, y] / 51 + 0.5)
                            printf "\033[38;5;%d;48;5;%dm▀", top, bottom
                        }
                    }
                    printf "\033[0m\n"
                }
            }
        '; then
        log_warn "Could not render a terminal preview for ${image}."
    fi
}

photo_picker_choose() {
    local count="${#LIB_PATHS[@]}"
    local index="${PHOTO_SELECTION:-0}"
    local input scene_label input_number
    local magick_bin=""
    local crop_gravity="${CROP_GRAVITY:-center}"

    (( count > 1 )) || return 0
    [[ -t 0 && -t 1 ]] || return 0

    if command -v magick >/dev/null 2>&1; then
        magick_bin="magick"
    elif command -v convert >/dev/null 2>&1; then
        magick_bin="convert"
    fi

    while :; do
        printf '\033[0m\033[2J\033[H'
        scene_label="$(photo_scene_label "${LIB_PRESETS[$index]}" "${LIB_NAMES[$index]}")"
        printf '\n%s%s── Choose your scene%s  (%d/%d)\n' "$C_BOLD" "$C_ACCENT" "$C_RESET" "$((index + 1))" "$count"
        printf '   %s\n   %s  ·  %s\n\n' "$scene_label" "${LIB_NAMES[$index]}" "${LIB_META[$index]}"
        printf '  [Enter] choose this frame   [n] next   [p] previous   [1-%d] jump   [q] cancel\n\n' "$count"
        photo_show_thumbnail "${LIB_PATHS[$index]}" "$magick_bin" "$crop_gravity"
        printf '\n> '
        IFS= read -r input || { printf '\033[0m'; die "Could not read the selected scene."; }

        case "${input,,}" in
            "") printf '\033[0m'; PHOTO_SELECTION="$index"; return 0 ;;
            n|next) index=$(((index + 1) % count)) ;;
            p|prev|previous) index=$(((index + count - 1) % count)) ;;
            q|quit)
                printf '\033[0m'
                log_info "Installation cancelled before making changes."
                exit 0
                ;;
            *[!0-9]*)
                log_warn "Enter a photo number, n, p, or q."
                ;;
            *)
                input_number=$((10#$input))
                if (( input_number >= 1 && input_number <= count )); then
                    index=$((input_number - 1))
                else
                    log_warn "Choose a number from 1 to ${count}."
                fi
                ;;
        esac
    done
}

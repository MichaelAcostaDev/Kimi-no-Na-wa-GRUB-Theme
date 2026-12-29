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
    local image="$1" magick_bin="$2" width="$3" height="$4"
    local temp
    temp="$(mktemp --suffix=.png)" || return 1
    "$magick_bin" "$image" -auto-orient -resize "${width}x${height}^" -gravity "${5:-center}" -extent "${width}x${height}" -strip "PNG24:${temp}" 2>/dev/null || { rm -f "$temp"; return 1; }
    printf '\033_Ga=T,f=100,q=2;'"$(base64 -w0 "$temp")"'\033\\'
    rm -f "$temp"
}

photo_render_iterm() {
    local image="$1" magick_bin="$2" width="$3" height="$4" temp
    temp="$(mktemp --suffix=.png)" || return 1
    "$magick_bin" "$image" -auto-orient -resize "${width}x${height}^" -gravity "${5:-center}" -extent "${width}x${height}" -strip "PNG24:${temp}" 2>/dev/null || { rm -f "$temp"; return 1; }
    printf '\033]1337;File=inline=1;width=%d;height=%d:;%s\a' "$width" "$height" "$(base64 -w0 "$temp")"
    rm -f "$temp"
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
    local thumbnail_width=64
    local thumbnail_height=36
    local terminal_columns="${COLUMNS:-80}"
    local use_truecolor=0

    if [[ ! -t 1 || -z "$magick_bin" ]]; then
        return 0
    fi

    if [[ "$terminal_columns" =~ ^[0-9]+$ ]] && ((terminal_columns < thumbnail_width + 4)); then
        thumbnail_width=$((terminal_columns - 2))
        ((thumbnail_width % 2 == 0)) || thumbnail_width=$((thumbnail_width - 1))
        ((thumbnail_width >= 2)) || thumbnail_width=2
        thumbnail_height=$((thumbnail_width * 9 / 16))
        ((thumbnail_height % 2 == 0)) || thumbnail_height=$((thumbnail_height + 1))
    fi

    if [[ "${COLORTERM:-}" == "truecolor" || "${COLORTERM:-}" == "24bit" ]]; then
        use_truecolor=1
    fi

    # Preferred terminal-native image protocols. Each renderer receives a
    # locally cropped copy and the original photograph is never modified.
    if [[ -n "${KITTY_WINDOW_ID:-}" || "${TERM:-}" == *kitty* ]]; then
        if photo_render_kitty "$image" "$magick_bin" "$thumbnail_width" "$thumbnail_height" "$crop_gravity"; then
            printf '\033[0m\n'
            return 0
        fi
    fi

    if [[ "${TERM:-}" == *sixel* || -n "${SIXEL_SUPPORT:-}" ]] && command -v chafa >/dev/null 2>&1; then
        if chafa --format=sixels --size "${thumbnail_width}x${thumbnail_height}" --crop="16:9" "$image" >/dev/null 2>&1; then
            chafa --format=sixels --size "${thumbnail_width}x${thumbnail_height}" --crop="16:9" "$image"
            printf '\033[0m\n'
            return 0
        fi
    fi

    if [[ "${TERM_PROGRAM:-}" == "iTerm.app" || "${LC_TERMINAL:-}" == "iTerm2" ]]; then
        if photo_render_iterm "$image" "$magick_bin" "$thumbnail_width" "$thumbnail_height" "$crop_gravity"; then
            printf '\033[0m\n'
            return 0
        fi
    fi

    if command -v chafa >/dev/null 2>&1; then
        if chafa --format=symbols --size "${thumbnail_width}x${thumbnail_height}" --colors=full "$image"; then
            printf '\033[0m\n'
            return 0
        fi
    fi

    if command -v viu >/dev/null 2>&1; then
        if viu -w "$thumbnail_width" -h "$thumbnail_height" "$image"; then
            printf '\033[0m\n'
            return 0
        fi
    fi

    if ! "$magick_bin" "$image" -auto-orient \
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
        scene_label="$(photo_scene_label "${LIB_PRESETS[$index]}" "${LIB_NAMES[$index]}")"
        printf '\n%s%s── Choose your scene%s  (%d/%d)\n' "$C_BOLD" "$C_ACCENT" "$C_RESET" "$((index + 1))" "$count"
        printf '   %s\n   %s  ·  %s\n\n' "$scene_label" "${LIB_NAMES[$index]}" "${LIB_META[$index]}"
        photo_show_thumbnail "${LIB_PATHS[$index]}" "$magick_bin" "$crop_gravity"
        printf '\n  [Enter] choose this frame   [n] next   [p] previous   [1-%d] jump   [q] cancel\n> ' "$count"
        IFS= read -r input || die "Could not read the selected scene."

        case "${input,,}" in
            "") PHOTO_SELECTION="$index"; return 0 ;;
            n|next) index=$(((index + 1) % count)) ;;
            p|prev|previous) index=$(((index + count - 1) % count)) ;;
            q|quit)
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

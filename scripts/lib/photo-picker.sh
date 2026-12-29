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

photo_show_thumbnail() {
    local image="$1"
    local magick_bin="$2"

    if [[ ! -t 1 || -z "$magick_bin" ]]; then
        return 0
    fi

    "$magick_bin" "$image" -auto-orient -thumbnail '40x20!' -depth 8 txt:- 2>/dev/null |
        awk '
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
                if (y % 2 == 1) {
                    for (col = 0; col < 40; col++) {
                        printf "\033[38;2;%d;%d;%dm\033[48;2;%d;%d;%dm▀",
                            red[col, y - 1], green[col, y - 1], blue[col, y - 1],
                            red[col, y], green[col, y], blue[col, y]
                    }
                    printf "\033[0m\n"
                }
            }
        '
}

photo_picker_choose() {
    local count="${#LIB_PATHS[@]}"
    local index="${PHOTO_SELECTION:-0}"
    local input scene_label input_number
    local magick_bin=""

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
        photo_show_thumbnail "${LIB_PATHS[$index]}" "$magick_bin"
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

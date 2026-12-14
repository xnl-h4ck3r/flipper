#include <furi.h>
#include <gui/gui.h>
#include <input/input.h>
#include <stdio.h>

#include "chart_data.h"

#define CELL    4
#define GRID_X  2
#define GRID_Y  6
#define PANEL_X 57
#define PANEL_W (128 - PANEL_X)
#define SWATCH  7

static const char RANKS[] = "AKQJT98765432";
static const char* const PROFILE_NAME[] = {"Standard", "Low-stakes"};

typedef struct {
    FuriMutex* mutex;
    uint8_t row, col; /* cursor: rows and columns run A to 2 */
    uint8_t stack; /* index into PF_STACKS */
    uint8_t spot; /* index into PF_SPOTS, always one played at this stack */
    uint8_t profile; /* 0 standard, 1 low-stakes league */
} PushFold;

static uint8_t family_of(uint8_t stack) {
    return stack < PF_SHORT_COUNT ? 0 : 1;
}

/* '1'-'3' for the spot's actions, '0' fold, '-' a hand that never reaches the spot. */
static char code_at(const PushFold* s, uint8_t stack, uint8_t row, uint8_t col) {
    return PF_CHARTS[s->profile][s->spot][stack][row * 13 + col];
}

/* A spot's place among the spots played at its stacks, and the spot at a place (the last if past it). */
static uint8_t spot_place(uint8_t spot) {
    uint8_t place = 0;
    for(uint8_t i = 0; i < spot; i++)
        if(PF_SPOTS[i].family == PF_SPOTS[spot].family) place++;
    return place;
}

static uint8_t spot_count(uint8_t family) {
    uint8_t count = 0;
    for(uint8_t i = 0; i < PF_SPOT_COUNT; i++)
        if(PF_SPOTS[i].family == family) count++;
    return count;
}

static uint8_t spot_at_place(uint8_t family, uint8_t place) {
    uint8_t found = 0;
    for(uint8_t i = 0; i < PF_SPOT_COUNT; i++) {
        if(PF_SPOTS[i].family != family) continue;
        found = i;
        if(place-- == 0) break;
    }
    return found;
}

static void hand_name(uint8_t row, uint8_t col, char out[4]) {
    uint8_t hi = row < col ? row : col, lo = row < col ? col : row;
    out[0] = RANKS[hi];
    out[1] = RANKS[lo];
    out[2] = row == col ? '\0' : col > row ? 's' : 'o';
    out[3] = '\0';
}

/* Share of the 1,326 starting combos that play (don't fold), rounded as in the trainer. */
static uint8_t played_pct(const PushFold* s) {
    uint32_t combos = 0;
    for(uint8_t r = 0; r < 13; r++) {
        for(uint8_t c = 0; c < 13; c++) {
            char code = code_at(s, s->stack, r, c);
            if(code != '0' && code != '-') combos += r == c ? 6 : c > r ? 4 : 12;
        }
    }
    return (combos * 100 + 663) / 1326;
}

/* An action's mark: solid for the spot's first action, a checker for its second, a ring for its
 * third, a dot for fold and nothing for a hand that never gets here. In the grid (size CELL) rings
 * and dots sit in the top-left 3x3, so neighbouring cells stay apart. */
static void draw_mark(Canvas* canvas, int32_t x, int32_t y, uint8_t size, char code) {
    uint8_t inner = size == CELL ? CELL - 1 : size;
    switch(code) {
    case '1':
        canvas_draw_box(canvas, x, y, size, size);
        break;
    case '2':
        for(uint8_t j = 0; j < size; j++)
            for(uint8_t i = j & 1; i < size; i += 2)
                canvas_draw_dot(canvas, x + i, y + j);
        break;
    case '3':
        canvas_draw_frame(canvas, x, y, inner, inner);
        break;
    case '0':
        canvas_draw_dot(canvas, x + inner / 2, y + inner / 2);
        break;
    default:
        break;
    }
}

static void draw_callback(Canvas* canvas, void* ctx) {
    PushFold* s = ctx;
    furi_check(furi_mutex_acquire(s->mutex, FuriWaitForever) == FuriStatusOk);
    canvas_clear(canvas);
    canvas_set_color(canvas, ColorBlack);

    for(uint8_t r = 0; r < 13; r++)
        for(uint8_t c = 0; c < 13; c++)
            draw_mark(canvas, GRID_X + c * CELL, GRID_Y + r * CELL, CELL, code_at(s, s->stack, r, c));
    /* The cursor: a white ring inside a black one, so it shows on any mark. */
    int32_t cur_x = GRID_X + s->col * CELL, cur_y = GRID_Y + s->row * CELL;
    canvas_draw_frame(canvas, cur_x - 2, cur_y - 2, CELL + 4, CELL + 4);
    canvas_set_color(canvas, ColorWhite);
    canvas_draw_frame(canvas, cur_x - 1, cur_y - 1, CELL + 2, CELL + 2);
    canvas_set_color(canvas, ColorBlack);

    const PfSpot* spot = &PF_SPOTS[s->spot];
    char buf[24];
    const int32_t cx = PANEL_X + PANEL_W / 2;

    canvas_set_font(canvas, FontPrimary);
    snprintf(buf, sizeof(buf), "%s %ubb", spot->name, PF_STACKS[s->stack]);
    canvas_draw_str_aligned(canvas, cx, 0, AlignCenter, AlignTop, buf);
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str_aligned(canvas, cx, 10, AlignCenter, AlignTop, PROFILE_NAME[s->profile]);

    /* The hand under the cursor and what to do with it at this stack. */
    char hand[4];
    hand_name(s->row, s->col, hand);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str_aligned(canvas, PANEL_X + 3, 27, AlignLeft, AlignCenter, hand);
    char code = code_at(s, s->stack, s->row, s->col);
    if(code == '-') {
        canvas_draw_str_aligned(canvas, 117, 27, AlignCenter, AlignCenter, "-");
    } else {
        const char* act = code == '0' ? "FOLD" : spot->actions[code - '1'];
        int32_t w = canvas_string_width(canvas, act) + 7;
        int32_t bx = 127 - w;
        if(code != '0') {
            canvas_draw_rbox(canvas, bx, 21, w, 13, 2);
            canvas_set_color(canvas, ColorWhite);
        } else {
            canvas_draw_rframe(canvas, bx, 21, w, 13, 2);
        }
        canvas_draw_str_aligned(canvas, bx + w / 2 + 1, 27, AlignCenter, AlignCenter, act);
        canvas_set_color(canvas, ColorBlack);
    }

    /* Every stack this spot is played at, the chart's stack highlighted, with this hand's mark under it. */
    uint8_t first = family_of(s->stack) ? PF_SHORT_COUNT : 0;
    uint8_t count = family_of(s->stack) ? PF_STACK_COUNT - PF_SHORT_COUNT : PF_SHORT_COUNT;
    uint8_t slot_w = PANEL_W / count;
    canvas_set_font(canvas, FontSecondary);
    for(uint8_t i = 0; i < count; i++) {
        uint8_t st = first + i;
        int32_t x = PANEL_X + 1 + i * slot_w;
        int32_t mid = x + (slot_w - 1) / 2;
        snprintf(buf, sizeof(buf), "%u", PF_STACKS[st]);
        if(st == s->stack) {
            canvas_draw_rbox(canvas, x, 36, slot_w - 1, 9, 1);
            canvas_set_color(canvas, ColorWhite);
        }
        canvas_draw_str_aligned(canvas, mid + 1, 40, AlignCenter, AlignCenter, buf);
        canvas_set_color(canvas, ColorBlack);
        draw_mark(canvas, mid - SWATCH / 2, 46, SWATCH, code_at(s, st, s->row, s->col));
    }

    snprintf(buf, sizeof(buf), "%u%% of hands", played_pct(s));
    canvas_draw_str_aligned(canvas, cx, 63, AlignCenter, AlignBottom, buf);

    furi_mutex_release(s->mutex);
}

static void input_callback(InputEvent* event, void* ctx) {
    furi_message_queue_put(ctx, event, FuriWaitForever);
}

int32_t pushfold_app(void* p) {
    UNUSED(p);
    PushFold* s = malloc(sizeof(PushFold));
    *s = (PushFold){.mutex = furi_mutex_alloc(FuriMutexTypeNormal), .stack = 2};

    FuriMessageQueue* queue = furi_message_queue_alloc(8, sizeof(InputEvent));
    ViewPort* view_port = view_port_alloc();
    view_port_draw_callback_set(view_port, draw_callback, s);
    view_port_input_callback_set(view_port, input_callback, queue);
    Gui* gui = furi_record_open(RECORD_GUI);
    gui_add_view_port(gui, view_port, GuiLayerFullscreen);

    InputEvent ev;
    bool running = true;
    while(running && furi_message_queue_get(queue, &ev, FuriWaitForever) == FuriStatusOk) {
        bool step = ev.type == InputTypePress || ev.type == InputTypeRepeat;
        furi_check(furi_mutex_acquire(s->mutex, FuriWaitForever) == FuriStatusOk);
        switch(ev.key) {
        case InputKeyUp:
            if(step) s->row = (s->row + 12) % 13;
            break;
        case InputKeyDown:
            if(step) s->row = (s->row + 1) % 13;
            break;
        case InputKeyLeft:
            if(step) s->col = (s->col + 12) % 13;
            break;
        case InputKeyRight:
            if(step) s->col = (s->col + 1) % 13;
            break;
        case InputKeyOk:
            /* OK: the next spot at this stack. Hold OK: the next stack, keeping the spot's place
             * (the button's first move, then the big blind's), so Push becomes Open at 20bb. */
            if(ev.type == InputTypeShort) {
                uint8_t family = PF_SPOTS[s->spot].family;
                s->spot = spot_at_place(family, (spot_place(s->spot) + 1) % spot_count(family));
            }
            if(ev.type == InputTypeLong) {
                uint8_t place = spot_place(s->spot);
                s->stack = (s->stack + 1) % PF_STACK_COUNT;
                s->spot = spot_at_place(family_of(s->stack), place);
            }
            break;
        case InputKeyBack:
            if(ev.type == InputTypeShort) running = false;
            if(ev.type == InputTypeLong) s->profile ^= 1;
            break;
        default:
            break;
        }
        furi_mutex_release(s->mutex);
        view_port_update(view_port);
    }

    gui_remove_view_port(gui, view_port);
    furi_record_close(RECORD_GUI);
    view_port_free(view_port);
    furi_message_queue_free(queue);
    furi_mutex_free(s->mutex);
    free(s);
    return 0;
}

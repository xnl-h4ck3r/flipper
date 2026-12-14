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
#define SLOT_W  14

static const char RANKS[] = "AKQJT98765432";
static const char* const CHART_NAME[] = {"Push", "Call"};
static const char* const ACTION_NAME[] = {"SHOVE", "CALL"};
static const char* const PROFILE_NAME[] = {"Standard", "Low-stakes"};

typedef struct {
    FuriMutex* mutex;
    uint8_t row, col; /* cursor: rows and columns run A to 2 */
    uint8_t stack; /* index into PF_STACKS */
    uint8_t chart; /* 0 button shoves, 1 big blind calls */
    uint8_t profile; /* 0 standard, 1 low-stakes league */
} PushFold;

static bool in_range(const PushFold* s, uint8_t stack, uint8_t row, uint8_t col) {
    return PF_CHARTS[s->profile][s->chart][stack][row] & (1u << col);
}

static void hand_name(uint8_t row, uint8_t col, char out[4]) {
    uint8_t hi = row < col ? row : col, lo = row < col ? col : row;
    out[0] = RANKS[hi];
    out[1] = RANKS[lo];
    out[2] = row == col ? '\0' : col > row ? 's' : 'o';
    out[3] = '\0';
}

/* Share of the 1,326 starting combos in the current chart, rounded as in the trainer. */
static uint8_t range_pct(const PushFold* s) {
    uint32_t combos = 0;
    for(uint8_t r = 0; r < 13; r++)
        for(uint8_t c = 0; c < 13; c++)
            if(in_range(s, s->stack, r, c)) combos += r == c ? 6 : c > r ? 4 : 12;
    return (combos * 100 + 663) / 1326;
}

static void draw_callback(Canvas* canvas, void* ctx) {
    PushFold* s = ctx;
    furi_check(furi_mutex_acquire(s->mutex, FuriWaitForever) == FuriStatusOk);
    canvas_clear(canvas);
    canvas_set_color(canvas, ColorBlack);

    /* The chart: in-range hands solid, the rest a dot. */
    for(uint8_t r = 0; r < 13; r++) {
        for(uint8_t c = 0; c < 13; c++) {
            int32_t x = GRID_X + c * CELL, y = GRID_Y + r * CELL;
            if(in_range(s, s->stack, r, c))
                canvas_draw_box(canvas, x, y, CELL, CELL);
            else
                canvas_draw_dot(canvas, x + 1, y + 1);
        }
    }
    canvas_set_color(canvas, ColorXOR);
    canvas_draw_frame(
        canvas, GRID_X + s->col * CELL - 1, GRID_Y + s->row * CELL - 1, CELL + 2, CELL + 2);
    canvas_set_color(canvas, ColorBlack);

    char buf[24];
    const int32_t cx = PANEL_X + PANEL_W / 2;

    canvas_set_font(canvas, FontPrimary);
    snprintf(buf, sizeof(buf), "%s %ubb", CHART_NAME[s->chart], PF_STACKS[s->stack]);
    canvas_draw_str_aligned(canvas, cx, 1, AlignCenter, AlignTop, buf);
    canvas_set_font(canvas, FontSecondary);
    canvas_draw_str_aligned(canvas, cx, 12, AlignCenter, AlignTop, PROFILE_NAME[s->profile]);

    /* The hand under the cursor and what to do with it at this stack. */
    char hand[4];
    hand_name(s->row, s->col, hand);
    canvas_set_font(canvas, FontPrimary);
    canvas_draw_str_aligned(canvas, PANEL_X + 3, 30, AlignLeft, AlignCenter, hand);
    bool yes = in_range(s, s->stack, s->row, s->col);
    const char* act = yes ? ACTION_NAME[s->chart] : "FOLD";
    int32_t w = canvas_string_width(canvas, act) + 7;
    int32_t bx = 127 - w;
    if(yes) {
        canvas_draw_rbox(canvas, bx, 24, w, 13, 2);
        canvas_set_color(canvas, ColorWhite);
    } else {
        canvas_draw_rframe(canvas, bx, 24, w, 13, 2);
    }
    canvas_draw_str_aligned(canvas, bx + w / 2 + 1, 30, AlignCenter, AlignCenter, act);
    canvas_set_color(canvas, ColorBlack);

    /* Every stack, filled where this hand is in range; the chart's stack underlined. */
    canvas_set_font(canvas, FontSecondary);
    for(uint8_t i = 0; i < PF_STACK_COUNT; i++) {
        int32_t x = PANEL_X + 1 + i * SLOT_W;
        snprintf(buf, sizeof(buf), "%u", PF_STACKS[i]);
        if(in_range(s, i, s->row, s->col)) {
            canvas_draw_rbox(canvas, x, 40, SLOT_W - 1, 11, 1);
            canvas_set_color(canvas, ColorWhite);
        }
        canvas_draw_str_aligned(canvas, x + SLOT_W / 2, 45, AlignCenter, AlignCenter, buf);
        canvas_set_color(canvas, ColorBlack);
        if(i == s->stack) canvas_draw_line(canvas, x + 2, 53, x + SLOT_W - 4, 53);
    }

    snprintf(buf, sizeof(buf), "%u%% of hands", range_pct(s));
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
            if(ev.type == InputTypeShort) s->chart ^= 1;
            if(ev.type == InputTypeLong) s->stack = (s->stack + 1) % PF_STACK_COUNT;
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

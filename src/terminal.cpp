#include "terminal.h"
#include "theme.h"

#include <QClipboard>
#include <QEventLoopLocker>
#include <memory>
#include <QFontDatabase>
#include <QGuiApplication>
#include <QPainter>
#include <QProcess>
#include <QSocketNotifier>
#include <QWheelEvent>
#include <fcntl.h>
#include <pty.h>
#include <unistd.h>

Terminal::Terminal(Theme *theme) : m_theme(theme) {
    setAcceptedMouseButtons(Qt::LeftButton);
    setClip(true);
    connect(qApp, &QGuiApplication::lastWindowClosed, this, &Terminal::closeClient);
    connect(theme, &Theme::changed, this, &Terminal::applyTheme);
    connect(this, &QQuickItem::activeFocusChanged, this, [this] { update(); });
    applyTheme();
}

Terminal::~Terminal() { closeClient(); }

void Terminal::applyTheme() {
    m_font = QFontDatabase::systemFont(QFontDatabase::FixedFont);
    m_font.setPixelSize(m_theme->textSize() + 2);
    m_font.setKerning(false);
    const QFontMetricsF fm(m_font);
    m_cellWidth = fm.horizontalAdvance('M');
    m_cellHeight = qCeil(fm.height()) + 2;
    resizeGrid();
    if (!m_vt)
        return;
    auto colors = m_theme->colors();
    const QStringList palette{"background", "red", "green", "yellow", "blue", "magenta", "cyan", "foreground",
                              "muted",      "red", "green", "yellow", "blue", "magenta", "cyan", "foreground"};
    for (int i = 0; i < palette.size(); ++i) {
        auto key = palette[i];
        if (i > 8 && colors.contains("bright_" + key))
            key = "bright_" + key;
        auto c = colors.value(key).value<QColor>();
        VTermColor rgb;
        vterm_color_rgb(&rgb, c.red(), c.green(), c.blue());
        vterm_state_set_palette_color(vterm_obtain_state(m_vt), i, &rgb);
    }
    update();
}

void Terminal::closeClient() {
    delete m_reader;
    delete m_writer;
    m_reader = m_writer = nullptr;
    if (m_fd >= 0)
        ::close(m_fd);
    m_fd = -1;
    if (auto *client = m_client) {
        m_client = nullptr;
        disconnect(client, nullptr, this, nullptr);
        // Only the local tmux client belongs to this view. The server owns the agent.
        if (client->state() == QProcess::NotRunning) {
            client->deleteLater();
        } else {
            // Let Qt reap the viewer before it tears down the event loop.
            auto hold = std::make_shared<QEventLoopLocker>();
            connect(client, &QProcess::finished, client, [client, hold] { client->deleteLater(); });
            client->kill();
        }
    }
    if (m_vt)
        vterm_free(m_vt);
    m_vt = nullptr;
    m_screen = nullptr;
    m_input.clear();
    m_id.clear();
    m_first = m_last = -1;
    m_cursor = true;
    update();
}

void Terminal::attach(const QString &socket, const QString &id) {
    if (id == m_id)
        return;
    closeClient();
    if (id.isEmpty() || socket.isEmpty())
        return;
    resizeGrid();
    int slave;
    winsize size{ushort(m_rows), ushort(m_cols), 0, 0};
    if (openpty(&m_fd, &slave, nullptr, nullptr, &size) < 0) {
        emit failed(tr("Could not allocate a terminal"));
        return;
    }
    fcntl(m_fd, F_SETFD, FD_CLOEXEC);
    fcntl(slave, F_SETFD, FD_CLOEXEC);
    fcntl(m_fd, F_SETFL, O_NONBLOCK);
    m_id = id;
    m_vt = vterm_new(m_rows, m_cols);
    vterm_set_utf8(m_vt, 1);
    m_screen = vterm_obtain_screen(m_vt);
    vterm_screen_enable_altscreen(m_screen, 1);
    static const VTermScreenCallbacks callbacks = [] {
        VTermScreenCallbacks cb{};
        cb.damage = [](VTermRect r, void *data) {
            auto *view = static_cast<Terminal *>(data);
            view->invalidateRows(r.start_row, r.end_row);
            return 1;
        };
        cb.movecursor = [](VTermPos current, VTermPos previous, int visible, void *data) {
            auto *view = static_cast<Terminal *>(data);
            view->m_cursor = visible;
            view->invalidateRows(previous.row, previous.row + 1);
            view->invalidateRows(current.row, current.row + 1);
            return 1;
        };
        cb.settermprop = [](VTermProp prop, VTermValue *value, void *data) {
            if (prop == VTERM_PROP_CURSORVISIBLE)
                static_cast<Terminal *>(data)->m_cursor = value->boolean;
            return 1;
        };
        return cb;
    }();
    vterm_screen_set_callbacks(m_screen, &callbacks, this);
    vterm_screen_set_damage_merge(m_screen, VTERM_DAMAGE_SCREEN);
    vterm_screen_reset(m_screen, 1);
    applyTheme();
    m_writer = new QSocketNotifier(m_fd, QSocketNotifier::Write, this);
    m_writer->setEnabled(false);
    connect(m_writer, &QSocketNotifier::activated, this, &Terminal::flushInput);
    vterm_output_set_callback(
        m_vt,
        [](const char *data, size_t len, void *ptr) {
            auto *view = static_cast<Terminal *>(ptr);
            view->m_input.append(data, len);
            view->flushInput();
        },
        this);
    m_reader = new QSocketNotifier(m_fd, QSocketNotifier::Read, this);
    connect(m_reader, &QSocketNotifier::activated, this, &Terminal::readOutput);
    auto *client = m_client = new QProcess(qApp);
    auto env = QProcessEnvironment::systemEnvironment();
    env.remove("TMUX");
    env.insert("TERM", "xterm-256color");
    client->setProcessEnvironment(env);
    client->setProcessChannelMode(QProcess::ForwardedChannels);
    client->setInputChannelMode(QProcess::ForwardedInputChannel);
    client->setChildProcessModifier([slave, client] {
        if (setsid() < 0 || ioctl(slave, TIOCSCTTY, 0) < 0)
            client->failChildProcessModifier("setsid/tty", errno);
        for (int fd = 0; fd < 3; ++fd)
            if (dup2(slave, fd) < 0)
                client->failChildProcessModifier("dup2", errno);
        ::close(slave);
    });
    connect(client, &QProcess::finished, this, [this](int code) {
        closeClient();
        if (code)
            emit failed(tr("Session disconnected"));
        emit detached();
    });
    connect(client, &QProcess::errorOccurred, this, [this](auto e) {
        if (e != QProcess::FailedToStart)
            return;
        auto message = m_client->errorString();
        closeClient();
        emit failed(message);
    });
    client->start("tmux", {"-u", "-L", socket, "attach-session", "-t", "=" + id});
    ::close(slave);
}

void Terminal::readOutput() {
    char data[16384];
    // Yield between bursts so a verbose build cannot starve keyboard events.
    for (int i = 0; i < 16; ++i) {
        auto n = ::read(m_fd, data, sizeof data);
        if (n <= 0) {
            if (!n || (errno != EAGAIN && errno != EINTR))
                m_reader->setEnabled(false);
            break;
        }
        vterm_input_write(m_vt, data, n);
    }
    vterm_screen_flush_damage(m_screen);
}

void Terminal::invalidateRows(int start, int end) {
    update(QRect(0, start * m_cellHeight, qCeil(width()), (end - start) * m_cellHeight));
}

void Terminal::flushInput() {
    while (!m_input.isEmpty()) {
        auto n = ::write(m_fd, m_input.constData(), m_input.size());
        if (n < 0 && errno == EINTR)
            continue;
        if (n <= 0) {
            if (errno != EAGAIN)
                m_input.clear();
            break;
        }
        m_input.remove(0, n);
    }
    m_writer->setEnabled(!m_input.isEmpty());
}

void Terminal::geometryChange(const QRectF &now, const QRectF &old) {
    QQuickPaintedItem::geometryChange(now, old);
    resizeGrid();
}

void Terminal::resizeGrid() {
    int rows = qBound(2, int(height() / m_cellHeight), 500);
    int cols = qBound(10, int(width() / m_cellWidth), 1000);
    if (m_cols == cols && m_rows == rows)
        return;
    m_cols = cols;
    m_rows = rows;
    m_first = m_last = -1;
    if (!m_vt)
        return;
    vterm_set_size(m_vt, rows, cols);
    winsize size{ushort(rows), ushort(cols), 0, 0};
    ioctl(m_fd, TIOCSWINSZ, &size);
    update();
}

QColor Terminal::color(VTermColor c) const {
    if (VTERM_COLOR_IS_DEFAULT_BG(&c))
        return m_theme->background();
    if (VTERM_COLOR_IS_DEFAULT_FG(&c))
        return m_theme->foreground();
    vterm_screen_convert_color_to_rgb(m_screen, &c);
    return QColor(c.rgb.red, c.rgb.green, c.rgb.blue);
}

void Terminal::paint(QPainter *p) {
    if (!m_vt)
        return;
    VTermPos cursor{};
    vterm_state_get_cursorpos(vterm_obtain_state(m_vt), &cursor);
    const int baseline = QFontMetrics(m_font).ascent() + 1;
    const auto bg = m_theme->background();
    const auto emphasis = m_theme->emphasis();
    p->setFont(m_font);
    // Keep typing and cursor motion proportional to the affected rows.
    const auto clip = p->hasClipping() ? p->clipBoundingRect() : boundingRect();
    const int firstRow = qMax(0, qFloor(clip.top() / m_cellHeight));
    const int lastRow = qMin(m_rows, qCeil(clip.bottom() / m_cellHeight));
    for (int y = firstRow; y < lastRow; ++y) {
        for (int x = 0; x < m_cols; ++x) {
            VTermScreenCell cell{};
            if (!vterm_screen_get_cell(m_screen, {y, x}, &cell))
                continue;
            if (cell.chars[0] == UINT32_MAX)
                continue;
            QRectF rect(x * m_cellWidth, y * m_cellHeight, m_cellWidth * qMax(1, int(cell.width)), m_cellHeight);
            auto foreground = color(cell.fg), background = color(cell.bg);
            if (cell.attrs.reverse)
                std::swap(foreground, background);
            int offset = y * m_cols + x;
            if (m_first != m_last && offset >= qMin(m_first, m_last) && offset <= qMax(m_first, m_last)) {
                background = emphasis;
                foreground = bg;
            }
            if (background != bg)
                p->fillRect(rect, background);
            if (cell.chars[0]) {
                QFont font = m_font;
                font.setBold(cell.attrs.bold);
                font.setItalic(cell.attrs.italic);
                font.setUnderline(cell.attrs.underline);
                p->setFont(font);
                p->setPen(foreground);
                QString glyph;
                for (auto c : cell.chars) {
                    if (!c)
                        break;
                    glyph += QChar::fromUcs4(c);
                }
                p->drawText(rect.topLeft() + QPointF(0, baseline), glyph);
            }
            if (m_cursor && hasActiveFocus() && y == cursor.row && x == cursor.col)
                p->fillRect(QRectF(rect.x(), rect.y(), 2, rect.height()), emphasis);
        }
    }
}

void Terminal::keyPressEvent(QKeyEvent *e) {
    if (!m_vt)
        return;
    static const QHash<int, VTermKey> keys{{Qt::Key_Return, VTERM_KEY_ENTER},
                                           {Qt::Key_Enter, VTERM_KEY_ENTER},
                                           {Qt::Key_Tab, VTERM_KEY_TAB},
                                           {Qt::Key_Backtab, VTERM_KEY_TAB},
                                           {Qt::Key_Backspace, VTERM_KEY_BACKSPACE},
                                           {Qt::Key_Escape, VTERM_KEY_ESCAPE},
                                           {Qt::Key_Up, VTERM_KEY_UP},
                                           {Qt::Key_Down, VTERM_KEY_DOWN},
                                           {Qt::Key_Left, VTERM_KEY_LEFT},
                                           {Qt::Key_Right, VTERM_KEY_RIGHT},
                                           {Qt::Key_Insert, VTERM_KEY_INS},
                                           {Qt::Key_Delete, VTERM_KEY_DEL},
                                           {Qt::Key_Home, VTERM_KEY_HOME},
                                           {Qt::Key_End, VTERM_KEY_END},
                                           {Qt::Key_PageUp, VTERM_KEY_PAGEUP},
                                           {Qt::Key_PageDown, VTERM_KEY_PAGEDOWN}};
    const auto mods = e->modifiers();
    int bits = (mods.testFlag(Qt::AltModifier) ? VTERM_MOD_ALT : 0) |
               (mods.testFlag(Qt::ControlModifier) ? VTERM_MOD_CTRL : 0);
    int key = e->key();
    if (keys.contains(key) || (key >= Qt::Key_F1 && key <= Qt::Key_F12)) {
        if (mods.testFlag(Qt::ShiftModifier))
            bits |= VTERM_MOD_SHIFT;
        auto k = keys.value(key, VTermKey(VTERM_KEY_FUNCTION(key - Qt::Key_F1 + 1)));
        vterm_keyboard_key(m_vt, k, VTermModifier(bits));
    } else if (bits & VTERM_MOD_CTRL && key >= 32 && key < 127) {
        vterm_keyboard_unichar(m_vt, QChar(key).toLower().unicode(), VTermModifier(bits));
    } else {
        for (auto c : e->text().toUcs4())
            vterm_keyboard_unichar(m_vt, c, VTermModifier(bits));
    }
}

int Terminal::index(QPointF p) const {
    return qBound(0, int(p.y() / m_cellHeight), m_rows - 1) * m_cols +
           qBound(0, int(p.x() / m_cellWidth), m_cols - 1);
}

void Terminal::mousePressEvent(QMouseEvent *e) {
    forceActiveFocus();
    m_first = m_last = index(e->position());
    update();
}

void Terminal::mouseMoveEvent(QMouseEvent *e) {
    m_last = index(e->position());
    update();
}

void Terminal::wheelEvent(QWheelEvent *e) {
    if (!m_vt)
        return;
    auto i = index(e->position());
    vterm_mouse_move(m_vt, i / m_cols, i % m_cols, VTERM_MOD_NONE);
    int button = e->angleDelta().y() > 0 ? 4 : 5;
    vterm_mouse_button(m_vt, button, true, VTERM_MOD_NONE);
    vterm_mouse_button(m_vt, button, false, VTERM_MOD_NONE);
}

QString Terminal::selection(int first, int last) const {
    if (!m_vt || first < 0)
        return {};
    QStringList lines;
    QByteArray bytes(m_cols * VTERM_MAX_CHARS_PER_CELL * 4, 0);
    for (int i = first / m_cols; i <= last / m_cols; ++i) {
        VTermRect rect{i, i + 1, i == first / m_cols ? first % m_cols : 0,
                       i == last / m_cols ? last % m_cols + 1 : m_cols};
        auto n = vterm_screen_get_text(m_screen, bytes.data(), bytes.size(), rect);
        lines << QString::fromUtf8(bytes.constData(), n);
    }
    return lines.join('\n');
}

QString Terminal::contents() const { return selection(0, m_cols * m_rows - 1); }
void Terminal::copy() {
    if (m_first != m_last)
        QGuiApplication::clipboard()->setText(selection(qMin(m_first, m_last), qMax(m_first, m_last)));
}

void Terminal::paste() {
    if (!m_vt)
        return;
    auto data = QGuiApplication::clipboard()->text().left(1048576).remove(QChar(27)).toUtf8();
    vterm_keyboard_start_paste(m_vt);
    m_input.append(data);
    vterm_keyboard_end_paste(m_vt);
    flushInput();
}

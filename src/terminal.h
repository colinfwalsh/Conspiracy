#pragma once
#include <QQuickPaintedItem>
#include <vterm.h>

class Theme;
class QProcess;
class QSocketNotifier;

class Terminal : public QQuickPaintedItem {
    Q_OBJECT
public:
    explicit Terminal(Theme *theme);
    ~Terminal() override;
    Q_INVOKABLE void attach(const QString &socket, const QString &id);
    Q_INVOKABLE void copy();
    Q_INVOKABLE void paste();
    Q_INVOKABLE QString contents() const;
    void paint(QPainter *) override;
signals:
    void failed(const QString &message);
    void detached();

protected:
    void geometryChange(const QRectF &, const QRectF &) override;
    void keyPressEvent(QKeyEvent *) override;
    void mousePressEvent(QMouseEvent *) override;
    void mouseMoveEvent(QMouseEvent *) override;
    void wheelEvent(QWheelEvent *) override;

private:
    void closeClient();
    void resizeGrid();
    void invalidateRows(int start, int end);
    void readOutput();
    void flushInput();
    void applyTheme();
    int index(QPointF point) const;
    QString selection(int first, int last) const;
    QColor color(VTermColor value) const;
    Theme *m_theme;
    VTerm *m_vt = nullptr;
    VTermScreen *m_screen = nullptr;
    int m_fd = -1, m_rows = 24, m_cols = 80, m_cellHeight = 20, m_first = -1, m_last = -1;
    qreal m_cellWidth = 9;
    bool m_cursor = true;
    QFont m_font;
    QString m_id;
    QByteArray m_input;
    QSocketNotifier *m_reader = nullptr, *m_writer = nullptr;
    QProcess *m_client = nullptr;
};

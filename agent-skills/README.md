# agent-skills

Kho skill dùng chung của dự án. Mỗi skill là một thư mục riêng, trong đó có file `SKILL.md` (frontmatter `name`, `description` rồi đến nội dung hướng dẫn) và các file phụ nếu cần.

```
agent-skills/
  <ten-skill>/
    SKILL.md
    ...
```

## Dùng skill

Thư mục này chỉ để lưu trữ, agent không tự đọc. Mỗi người copy skill mình cần vào thư mục skill của công cụ đang dùng:

- **Claude Code:** copy vào `.claude/skills/<ten-skill>/` trong repo (dùng cho dự án này) hoặc `~/.claude/skills/<ten-skill>/` (dùng cho mọi dự án).
- **Công cụ khác (Cursor, Codex...):** copy vào thư mục skill hoặc rule mà công cụ đó hỗ trợ, theo tài liệu của công cụ.

Không commit bản copy; `agent-skills/` là bản gốc duy nhất. Khi sửa skill, sửa ở `agent-skills/` rồi commit để cả nhóm cùng cập nhật.

## Thêm skill mới

1. Tạo thư mục `agent-skills/<ten-skill>/` với `SKILL.md`.
2. Viết `description` rõ khi nào nên dùng skill, vì agent dựa vào dòng này để quyết định có gọi skill hay không.
3. Commit cùng thay đổi liên quan.

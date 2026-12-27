-- Marks elements with placeholder styles ("md2w ...") that postprocess.py
-- later swaps for the styles chosen by the user.

local mapped = {}
for key in (os.getenv("MD2W_MAPPED") or ""):gmatch("[^,]+") do
  mapped[key] = true
end

local TITLES = {
  note = "نکته", info = "اطلاعات", tip = "پیشنهاد", idea = "ایده",
  success = "نتیجه", warning = "هشدار", danger = "خطر",
  important = "مطلب مهم", example = "مثال", definition = "تعریف",
  question = "پرسش", abstract = "خلاصه", quote = "نقل‌قول",
  ayah = "آیه", hadith = "حدیث", translation = "ترجمه",
  ["ayah-tr"] = "ترجمه آیه", ["hadith-tr"] = "ترجمه حدیث", arabic = "متن عربی",
}
-- quoted texts get a title only when one is written after the marker
local UNTITLED = {
  ayah = true, hadith = true, translation = true, arabic = true,
  ["ayah-tr"] = true, ["hadith-tr"] = true,
}
local INLINE = { "ayah", "ayah-tr", "hadith", "hadith-tr", "arabic" }
local ALIASES = {
  summary = "abstract", tldr = "abstract", hint = "tip", check = "success",
  done = "success", help = "question", faq = "question", caution = "warning",
  attention = "warning", error = "danger", cite = "quote",
}

local function styled(blocks, name)
  -- pandoc forces "Compact" on Plain blocks, so turn them into paragraphs
  blocks = pandoc.Blocks(blocks)
  for i, block in ipairs(blocks) do
    if block.t == "Plain" then blocks[i] = pandoc.Para(block.content) end
  end
  return pandoc.Div(blocks, pandoc.Attr("", {}, { ["custom-style"] = name }))
end

-- The callout header of a paragraph: type, title inlines, remaining inlines.
local function header(block)
  if block.t ~= "Para" and block.t ~= "Plain" then return nil end
  local first = block.content[1]
  if not first or first.t ~= "Str" then return nil end
  local kind = first.text:match("^%[!([%a_%-]+)%][+-]?$")
  if not kind then return nil end

  local title, rest, after_break = pandoc.Inlines({}), pandoc.Inlines({}), false
  for i = 2, #block.content do
    local inline = block.content[i]
    if not after_break and (inline.t == "SoftBreak" or inline.t == "LineBreak") then
      after_break = true
    elseif after_break then
      rest:insert(inline)
    elseif not (#title == 0 and inline.t == "Space") then
      title:insert(inline)
    end
  end
  kind = kind:lower()
  kind = ALIASES[kind] or kind
  if not TITLES[kind] then kind = "note" end
  return kind, title, rest
end

local walk_blocks

local function walk_list(list, context)
  local key = list.t == "BulletList" and "bullet_list" or "ordered_list"
  local style = context or (mapped[key] and ("md2w " .. key:gsub("_", " ")))
  local items = list.content
  for i, item in ipairs(items) do
    local blocks = walk_blocks(item, context)
    if style then
      -- wrap runs of text only, so nested lists keep their own styles
      local out, run = pandoc.Blocks({}), pandoc.Blocks({})
      local function flush()
        if #run > 0 then
          out:insert(styled(run, style))
          run = pandoc.Blocks({})
        end
      end
      for _, block in ipairs(blocks) do
        if block.t == "Para" or block.t == "Plain" then
          run:insert(block)
        else
          flush()
          out:insert(block)
        end
      end
      flush()
      blocks = out
    end
    items[i] = blocks
  end
  list.content = items
  return list
end

local function walk_cells(rows, key)
  if not mapped[key] then return end
  for _, row in ipairs(rows) do
    for _, cell in ipairs(row.cells) do
      cell.contents = { styled(cell.contents, "md2w " .. key:gsub("_", " ")) }
    end
  end
end

local function callouts(quote)
  -- Pandoc merges quotes separated by a blank line; split them at each header.
  local groups, current = {}, { blocks = pandoc.Blocks({}) }
  for _, block in ipairs(quote.content) do
    local kind, title, rest = header(block)
    if kind then
      if current.kind or #current.blocks > 0 then table.insert(groups, current) end
      current = { kind = kind, title = title, blocks = pandoc.Blocks({}) }
      if #rest > 0 then current.blocks:insert(pandoc.Para(rest)) end
    else
      current.blocks:insert(block)
    end
  end
  table.insert(groups, current)

  local out = pandoc.Blocks({})
  for _, group in ipairs(groups) do
    if not group.kind then
      out:insert(pandoc.BlockQuote(walk_blocks(group.blocks, nil)))
    else
      local name = "md2w callout " .. group.kind
      local title = group.title
      if #title == 0 and not UNTITLED[group.kind] then
        title = pandoc.Inlines({ pandoc.Str(TITLES[group.kind]) })
      end
      if #title > 0 then
        if not mapped.callout_title then title = { pandoc.Strong(title) } end
        out:insert(styled({ pandoc.Para(title) }, "md2w callout title " .. group.kind))
      end
      for _, block in ipairs(walk_blocks(group.blocks, name)) do
        if block.t == "Para" or block.t == "Plain" then
          out:insert(styled({ block }, name))
        else
          out:insert(block)
        end
      end
    end
  end
  return out
end

-- `context` is the callout style that surrounds the blocks, if any.
walk_blocks = function(blocks, context)
  local out = pandoc.Blocks({})
  for _, block in ipairs(blocks) do
    if block.t == "BlockQuote" then
      out:extend(callouts(block))
    elseif block.t == "BulletList" or block.t == "OrderedList" then
      out:insert(walk_list(block, context))
    elseif block.t == "Div" then
      block.content = walk_blocks(block.content, context)
      out:insert(block)
    elseif block.t == "Table" then
      walk_cells(block.head.rows, "table_header")
      for _, body in ipairs(block.bodies) do walk_cells(body.body, "table_cell") end
      out:insert(block)
    else
      out:insert(block)
    end
  end
  return out
end

local function char_style(key, content)
  return pandoc.Span(content, pandoc.Attr("", {}, { ["custom-style"] = "md2w " .. key }))
end

return {
  { Pandoc = function(doc)
      doc.blocks = walk_blocks(doc.blocks, nil)
      return doc
    end },
  {
    Strong = function(el)
      if mapped.strong then return char_style("strong", el.content) end
    end,
    Emph = function(el)
      if mapped.emph then return char_style("emph", el.content) end
    end,
    Span = function(el)
      for _, class in ipairs(INLINE) do
        local key = class:gsub("-", "_")
        if el.classes:includes(class) and mapped[key] then
          return char_style((key:gsub("_", " ")), el.content)
        end
      end
      if mapped.highlight and el.classes:includes("mark") then
        return char_style("highlight", el.content)
      end
    end,
  },
}

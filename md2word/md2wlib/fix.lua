-- Persian text fixes (md2w -F). Only the output changes, never the .md file.
-- Code, math, URLs and Arabic quotations are left alone.

local CHARS = { [0x064A] = 0x06CC, [0x0643] = 0x06A9 }  -- ي -> ی, ك -> ک
for i = 0, 9 do CHARS[0x0660 + i] = 0x06F0 + i end      -- ٠-٩ -> ۰-۹
local PUNCT = { [44] = "،", [59] = "؛", [63] = "؟" }     -- , ; ?

local function is_arabic(c)
  return (c >= 0x0621 and c <= 0x064A) or (c >= 0x066E and c <= 0x06D3)
    or c == 0x06D5 or (c >= 0x06FA and c <= 0x06FF)
    or (c >= 0xFB50 and c <= 0xFDFF) or (c >= 0xFE70 and c <= 0xFEFC)
end

local function is_latin(c)
  return (c >= 65 and c <= 90) or (c >= 97 and c <= 122)
    or (c >= 0xC0 and c <= 0x24F)
end

local function is_digit(c)
  return c and ((c >= 48 and c <= 57) or (c >= 0x0660 and c <= 0x0669)
    or (c >= 0x06F0 and c <= 0x06F9))
end

local function is_url(text)
  return text:find("://", 1, true) or text:find("@", 1, true)
    or text:find("^www%.")
end

-- Nearest letter from position i in direction `step`: "fa", "latin" or nil.
local function script(codes, i, step)
  while codes[i] do
    if is_arabic(codes[i]) then return "fa" end
    if is_latin(codes[i]) then return "latin" end
    i = i + step
  end
end

-- A single Latin word inside Persian text ("از Word, است"), as opposed to the
-- punctuation of an English sentence.
local function is_lone_term(codes, i)
  local j = i - 1
  while codes[j] and (is_latin(codes[j]) or is_digit(codes[j])) do j = j - 1 end
  return script(codes, j, -1) == "fa" and script(codes, i + 1, 1) == "fa"
end

-- Fix a list of strings that together form one block of text.
local function fix_texts(texts)
  local codes, parts = {}, {}
  for n, text in ipairs(texts) do
    local from = #codes + 1
    for _, c in utf8.codes(text) do codes[#codes + 1] = c end
    parts[n] = { from, #codes, is_url(text) }
    codes[#codes + 1] = 32
  end
  for n, part in ipairs(parts) do
    local from, to, url = table.unpack(part)
    if not url then
      local out = {}
      for i = from, to do
        local c = codes[i]
        local char = utf8.char(CHARS[c] or c)
        if PUNCT[c] and not (is_digit(codes[i - 1]) and is_digit(codes[i + 1])) then
          local before = script(codes, i - 1, -1)
          if before == "fa" or (before == "latin" and is_lone_term(codes, i))
              or (not before and script(codes, i + 1, 1) == "fa") then
            char = PUNCT[c]
          end
        end
        out[#out + 1] = char
      end
      texts[n] = table.concat(out)
    end
  end
  return texts
end

-- Arabic quotations: marked by class or by a style name. Their translations
-- are Persian, so they are fixed like any other text.
local function is_arabic_quote(el)
  local names = { el.attributes["custom-style"] or "" }
  for _, class in ipairs(el.classes) do names[#names + 1] = class end
  for _, name in ipairs(names) do
    name = name:lower()
    local translation = name:find("%-tr$") or name:find(" tr$")
      or name:find("translation", 1, true) or name:find("ترجمه", 1, true)
    if not translation then
      for _, mark in ipairs({ "ayah", "hadith", "arabic", "آیه", "حدیث", "عربی" }) do
        if name:find(mark, 1, true) then return true end
      end
    end
  end
  return false
end

local function is_autolink(link)
  return link.classes:includes("uri") or link.classes:includes("email")
end

-- "متن ." -> "متن."
local function join_punctuation(inlines)
  local out, last = pandoc.Inlines({}), nil
  for i, inline in ipairs(inlines) do
    local following = inlines[i + 1]
    local drop = false
    if (inline.t == "Space" or inline.t == "SoftBreak") and last == "fa"
        and following and following.t == "Str" then
      local text = following.text
      for _, mark in ipairs({ ".", ",", "،" }) do
        if text:sub(1, #mark) == mark then
          -- not ".env" or ".5"
          local next_char = text:sub(#mark + 1)
          drop = next_char == "" or next_char:find("^[%p]") ~= nil
            or next_char:find("^»") ~= nil
        end
      end
    end
    if not drop then out:insert(inline) end
    local codes = {}
    for _, c in utf8.codes(pandoc.utils.stringify(inline)) do codes[#codes + 1] = c end
    last = script(codes, #codes, -1) or last
  end
  return out
end

local function fix_inlines(inlines)
  inlines = join_punctuation(inlines)
  local box = pandoc.Span(inlines)
  local texts = {}
  local skip_links = function(link)
    if is_autolink(link) then return link, false end
  end
  local skip_quotes = function(span)
    if is_arabic_quote(span) then return span, false end
  end
  -- the box itself has no class or style, so it is never skipped
  box:walk({ traverse = "topdown", Link = skip_links, Span = skip_quotes,
             Str = function(el) texts[#texts + 1] = el.text end })
  fix_texts(texts)
  local n = 0
  box = box:walk({
    traverse = "topdown",
    Link = skip_links,
    Span = skip_quotes,
    Str = function(el)
      n = n + 1
      el.text = texts[n]
      return el
    end,
    -- spaces before punctuation inside bold, italic, links, ...
    Inlines = join_punctuation,
  })
  return box.content
end

local function block(el)
  el.content = fix_inlines(el.content)
  return el, false
end

local filter = {
  traverse = "topdown",
  Div = function(el)
    if is_arabic_quote(el) then return el, false end
  end,
  Para = block,
  Plain = block,
  Header = block,
}

return {
  { Pandoc = function(doc)
      doc.blocks = doc.blocks:walk(filter)
      for _, key in ipairs({ "title", "subtitle", "author", "date", "abstract" }) do
        local value = doc.meta[key]
        if value and pandoc.utils.type(value) == "Inlines" then
          doc.meta[key] = fix_inlines(value)
        end
      end
      return doc
    end },
}

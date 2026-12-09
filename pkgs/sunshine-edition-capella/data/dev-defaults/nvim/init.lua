-- Neovim defaults of Sunshine OS Capella. Installed to ~/.config/nvim/init.lua by `sunshine-dev editors` (never over an existing file).
-- Options only, plus a small plugin set through lazy.nvim, which bootstraps itself when git and network are there.
vim.g.mapleader = " "
local o = vim.opt
o.number = true; o.relativenumber = true; o.signcolumn = "yes"; o.cursorline = true
o.expandtab = true; o.shiftwidth = 2; o.tabstop = 2; o.smartindent = true
o.ignorecase = true; o.smartcase = true; o.incsearch = true; o.hlsearch = false
o.termguicolors = true; o.scrolloff = 8; o.splitright = true; o.splitbelow = true
o.undofile = true; o.updatetime = 250; o.mouse = "a"; o.clipboard = "unnamedplus"
vim.keymap.set("n", "<leader>w", "<cmd>write<cr>")
vim.keymap.set("n", "<leader>q", "<cmd>quit<cr>")

local lazypath = vim.fn.stdpath("data") .. "/lazy/lazy.nvim"
if not vim.uv.fs_stat(lazypath) then
  if vim.fn.executable("git") == 0 then return end
  vim.fn.system({ "git", "clone", "--filter=blob:none", "--branch=stable",
    "https://github.com/folke/lazy.nvim.git", lazypath })
end
vim.opt.rtp:prepend(lazypath)
require("lazy").setup({
  { "nvim-telescope/telescope.nvim", dependencies = { "nvim-lua/plenary.nvim" },
    keys = {
      { "<leader>f", "<cmd>Telescope find_files<cr>" },
      { "<leader>g", "<cmd>Telescope live_grep<cr>" },
      { "<leader>b", "<cmd>Telescope buffers<cr>" },
    } },
  { "lewis6991/gitsigns.nvim", opts = {} },
  { "neovim/nvim-lspconfig" },
}, { install = { missing = true }, checker = { enabled = false } })

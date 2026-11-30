# Shape: lope bc388673 packaging/lope.rb. Source build from the v0.2.1 tag; no
# dependency on a moving wolf formula. The archive's digest exists only once the tag
# does, so it is filled where the formula is published, never in the tagged tree.
class Scent < Formula
  desc "Byte-oriented grep in wolf, held to GNU grep 3.12, with terminal colour"
  homepage "https://github.com/wolffe-lang/scent"
  url "https://github.com/wolffe-lang/scent/archive/refs/tags/v0.2.1.tar.gz"
  sha256 "SHA256-OF-THE-TAG-ARCHIVE"
  license "GPL-3.0-or-later"
  depends_on "llvm" => :build

  resource "wolf" do
    on_macos do
      on_arm do
        url "https://github.com/wolffe-lang/wolf-lang/releases/download/v0.2.42/wolf-0.2.42-aarch64-apple-darwin.tar.gz"
        sha256 "0ff7cdd717795bb239622a51078667a46312c2f386656496fc8fb90642c9ef98"
      end
    end
    on_linux do
      on_intel do
        url "https://github.com/wolffe-lang/wolf-lang/releases/download/v0.2.42/wolf-0.2.42-x86_64-unknown-linux-gnu.tar.gz"
        sha256 "6c4e02cefc1caf58b3fdf53364723ffac6d7be24c57ed6a739f7cf09271d179c"
      end
    end
  end

  def install
    source = buildpath
    resource("wolf").stage do
      odie "bundled std pin drift" unless (Pathname.pwd/"std/STD-REV").read.strip == "d58f9e1ce3af39b65a1502db21c7e6656b9f2b64"
      ENV["WOLF_STD"] = (Pathname.pwd/"std").to_s
      system "./wolf", "build", "--release", "--deny-warnings", source/"src/scent.lu", "-o", source/"scent"
    end
    bin.install "scent"
    (libexec/"gnubin").install_symlink bin/"scent" => "grep"
    (libexec/"gnubin").install "wrappers/egrep", "wrappers/fgrep"
    doc.install "README.md", "CHANGELOG.md"
  end

  def caveats
    "Optional grep/egrep/fgrep names are in #{libexec}/gnubin. They do not replace the system grep."
  end

  test do
    ENV["LC_ALL"] = "C"
    assert_equal "ab\n", pipe_output("#{bin}/scent -E '^a[ab]$'", "ab\nno\n", 0)
    assert_equal "aa\n", pipe_output("#{bin}/scent -G '\\(a\\)\\1'", "aa\nno\n", 0)
    (testpath/"tree").mkpath
    (testpath/"tree/a.txt").write "hit\n"
    (testpath/"tree/b.dat").write "miss\n"
    assert_equal "hit\n", shell_output("#{bin}/scent -rh --include='*.txt' hit tree")
    assert_equal "\e[01;31m\e[Khit\e[m\e[K\n", pipe_output("#{bin}/scent --color=always hit", "hit\n", 0)
    assert_match "scent #{version}", shell_output("#{bin}/scent --version")
  end
end

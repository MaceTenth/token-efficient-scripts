# token-efficient-scripts: sourced before each Bash command via CLAUDE_ENV_FILE.
# 1. zsh aborts a command whose unquoted glob matches nothing (`grep --include=*.py`); bash passes it through.
# 2. macOS ships no `timeout`. This covers the common GNU usage (-s, -k, s/m/h/d, exit 124).
if [ -n "${ZSH_VERSION:-}" ]; then setopt no_nomatch; fi
if ! command -v timeout >/dev/null 2>&1; then
timeout() { perl -e '
use POSIX ":sys_wait_h"; my ($sig,$kill)=("TERM",0);
while(@ARGV && $ARGV[0]=~/^-/){my $o=shift; if($o eq "--"){last} elsif($o=~/^(?:-s|--signal)$/){$sig=shift} elsif($o=~/^(?:-s|--signal=)(.+)/){$sig=$1} elsif($o=~/^(?:-k|--kill-after)$/){$kill=shift} elsif($o=~/^(?:-k|--kill-after=)(.+)/){$kill=$1} elsif($o=~/^(--foreground|--preserve-status|-v|--verbose)$/){} else{print STDERR "timeout: unsupported option $o\n";exit 125}}
sub secs{my $d=shift; $d=~/^(\d*\.?\d+)([smhd]?)$/ or do{print STDERR "timeout: invalid time interval $d\n";exit 125}; $1*{""=>1,s=>1,m=>60,h=>3600,d=>86400}->{$2}}
my $t=secs(shift); $kill=secs($kill) if $kill; $sig=~s/^SIG//;
my $p=fork; if(!$p){exec @ARGV or do{print STDERR "timeout: failed to run command $ARGV[0]: $!\n";POSIX::_exit($!==2?127:126)}}
use Time::HiRes qw(ualarm setitimer ITIMER_REAL); my $to=0;
$SIG{ALRM}=sub{ if(!$to){$to=1;kill $sig,$p; setitimer(ITIMER_REAL,$kill) if $kill} else{kill "KILL",$p} };
setitimer(ITIMER_REAL,$t) if $t>0; 1 while waitpid($p,0)<0 && $!{EINTR};
exit($to?124:($?&127)?128+($?&127):$?>>8)' -- "$@"; }
fi

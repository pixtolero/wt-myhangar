%{!?ver:%global ver 0.18.0}
%global debug_package %{nil}

Name:           wt-myhangar
Version:        %{ver}
Release:        1%{?dist}
Summary:        Unofficial War Thunder companion
License:        MIT
URL:            https://github.com/pixtolero/wt-myhangar
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch
BuildRequires:  make
Requires:       python3 >= 3.10
Requires:       python3-gobject
Requires:       gtk4 >= 4.12
Requires:       libadwaita >= 1.5
Requires:       librsvg2

%description
My Hangar helps with research grinds, lineups, matchmaking statistics from
your replays, vehicle comparison, update predictions and more. It is built
with GTK 4 and libadwaita and is not affiliated with Gaijin Entertainment.

%prep
%autosetup

%build

%install
make install DESTDIR=%{buildroot} PREFIX=%{_prefix} COMPILE=no

%files
%license LICENSE
%doc README.md CHANGELOG.md
%{_bindir}/wt-myhangar
%{_datadir}/wt-myhangar
%{_datadir}/applications/io.github.pixtolero.MyHangar.desktop
%{_datadir}/metainfo/io.github.pixtolero.MyHangar.metainfo.xml
%{_datadir}/icons/hicolor/scalable/apps/io.github.pixtolero.MyHangar.svg
%{_datadir}/icons/hicolor/symbolic/apps/io.github.pixtolero.MyHangar-symbolic.svg
%{_datadir}/licenses/%{name}

%changelog
* Sat Jan 02 2027 pixtolero <pixtolero@users.noreply.github.com> - 0.18.0-1
- Release 0.18.0 (see CHANGELOG.md)

* Wed Dec 30 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.17.1-1
- Release 0.17.1 (see CHANGELOG.md)

* Wed Dec 30 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.17.0-1
- Release 0.17.0 (see CHANGELOG.md)

* Tue Dec 29 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.16.0-1
- Release 0.16.0 (see CHANGELOG.md)

* Sun Dec 27 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.15.0-1
- Release 0.15.0 (see CHANGELOG.md)

* Sun Dec 27 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.14.1-1
- Release 0.14.1 (see CHANGELOG.md)

* Sun Dec 27 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.14.0-1
- Release 0.14.0 (see CHANGELOG.md)

* Sat Dec 26 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.13.3-1
- Release 0.13.3 (see CHANGELOG.md)

* Fri Dec 25 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.13.2-1
- Release 0.13.2 (see CHANGELOG.md)

* Fri Dec 25 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.10.5-1
- Release 0.10.5 (see CHANGELOG.md)

* Tue Dec 22 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.10.4-1
- Release 0.10.4 (see CHANGELOG.md)

* Sun Dec 20 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.10.3-1
- Release 0.10.3 (see CHANGELOG.md)

* Sun Dec 20 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.10.2-1
- Release 0.10.2 (see CHANGELOG.md)

* Sun Dec 20 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.10.1-1
- Release 0.10.1 (see CHANGELOG.md)

* Sat Dec 19 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.10.0-1
- Release 0.10.0 (see CHANGELOG.md)

* Fri Dec 18 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.9.0-1
- Release 0.9.0 (see CHANGELOG.md)

* Fri Dec 18 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.8.7-1
- Release 0.8.7 (see CHANGELOG.md)

* Thu Dec 17 2026 pixtolero <pixtolero@users.noreply.github.com> - 0.8.6-1
- Packaged for release (see CHANGELOG.md)

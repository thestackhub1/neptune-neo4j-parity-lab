# The embedded POM pins jackson-databind, which also brings in core and annotations.
s|<version>2[.]15[.]2</version>|<version>2.18.13</version>|
# The new jackson-core ships Java 21 classes. Use a compatible ASM via Shade,
# and mirror the upstream multi-release relocation for the new class directory.
/maven-shade-plugin/a\    <version>3.6.2</version>
s|META-INF/versions/19/|META-INF/versions/21/|g

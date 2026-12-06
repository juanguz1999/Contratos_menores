/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  eu.europa.esig.dss.model.DSSDocument
 *  eu.europa.esig.dss.pades.DSSFont
 *  eu.europa.esig.dss.pades.SignatureImageParameters
 *  eu.europa.esig.dss.pdf.pdfbox.visible.AbstractPdfBoxSignatureDrawer
 *  eu.europa.esig.dss.pdf.pdfbox.visible.defaultdrawer.DefaultImageDrawerUtils
 *  eu.europa.esig.dss.pdf.pdfbox.visible.defaultdrawer.JavaDSSFontMetrics
 *  eu.europa.esig.dss.pdf.visible.DSSFontMetrics
 *  eu.europa.esig.dss.pdf.visible.ImageUtils
 *  eu.europa.esig.dss.pdf.visible.SignatureFieldDimensionAndPosition
 *  org.apache.pdfbox.cos.COSName
 */
import eu.europa.esig.dss.model.DSSDocument;
import eu.europa.esig.dss.pades.DSSFont;
import eu.europa.esig.dss.pades.SignatureImageParameters;
import eu.europa.esig.dss.pdf.pdfbox.visible.AbstractPdfBoxSignatureDrawer;
import eu.europa.esig.dss.pdf.pdfbox.visible.defaultdrawer.DefaultImageDrawerUtils;
import eu.europa.esig.dss.pdf.pdfbox.visible.defaultdrawer.JavaDSSFontMetrics;
import eu.europa.esig.dss.pdf.visible.DSSFontMetrics;
import eu.europa.esig.dss.pdf.visible.ImageUtils;
import eu.europa.esig.dss.pdf.visible.SignatureFieldDimensionAndPosition;
import java.awt.Font;
import java.awt.Image;
import java.awt.image.BufferedImage;
import org.apache.pdfbox.cos.COSName;

/*
 * Duplicate member names - consider using --renamedupmembers true
 */
public final class d
extends AbstractPdfBoxSignatureDrawer {
    private SignatureFieldDimensionAndPosition a;
    public Image a;

    private JavaDSSFontMetrics a() {
        DSSFont dSSFont = this.parameters.getTextParameters().getFont();
        Font font = dSSFont.getJavaFont();
        float f = dSSFont.getSize() * ImageUtils.getScaleFactor((int)this.parameters.getZoom());
        Font font2 = font.deriveFont(f);
        return new JavaDSSFontMetrics(font2);
    }

    public final void draw() {
        this.a = this.buildSignatureFieldBox();
        BufferedImage bufferedImage = null;
        BufferedImage bufferedImage2 = null;
        if (this.parameters.getImage() != null) {
            bufferedImage = DefaultImageDrawerUtils.toBufferedImage((DSSDocument)this.parameters.getImage());
        }
        if (this.parameters.getTextParameters() != null && !this.parameters.getTextParameters().isEmpty()) {
            bufferedImage2 = DefaultImageDrawerUtils.createTextImage((SignatureImageParameters)this.parameters, (SignatureFieldDimensionAndPosition)this.a, (JavaDSSFontMetrics)this.a());
        }
        if (bufferedImage == null && bufferedImage2 == null) {
            throw new IllegalArgumentException("Image or text shall be defined in order to build a visual signature!");
        }
        bufferedImage = DefaultImageDrawerUtils.rotate((BufferedImage)DefaultImageDrawerUtils.mergeImages((BufferedImage)bufferedImage, bufferedImage2, (SignatureFieldDimensionAndPosition)this.a, (SignatureImageParameters)this.parameters), (double)this.a.getGlobalRotation());
        this.a = bufferedImage;
    }

    protected final String getExpectedColorSpaceName() {
        return COSName.DEVICERGB.getName();
    }

    protected final /* synthetic */ DSSFontMetrics getDSSFontMetrics() {
        return this.a();
    }
}

/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  eu.europa.esig.dss.pades.SignatureImageParameters
 *  eu.europa.esig.dss.pdf.AnnotationBox
 *  eu.europa.esig.dss.pdf.pdfbox.visible.PdfBoxSignatureDrawer
 *  eu.europa.esig.dss.pdf.visible.DSSFontMetrics
 *  eu.europa.esig.dss.pdf.visible.SignatureFieldBoxBuilder
 *  eu.europa.esig.dss.utils.Utils
 *  org.apache.pdfbox.cos.COSName
 *  org.apache.pdfbox.pdmodel.PDDocument
 *  org.apache.pdfbox.pdmodel.PDDocumentCatalog
 *  org.apache.pdfbox.pdmodel.PDPage
 *  org.apache.pdfbox.pdmodel.common.PDRectangle
 *  org.apache.pdfbox.pdmodel.graphics.color.PDOutputIntent
 *  org.apache.pdfbox.pdmodel.interactive.annotation.PDAnnotationWidget
 *  org.apache.pdfbox.pdmodel.interactive.digitalsignature.SignatureOptions
 *  org.apache.pdfbox.pdmodel.interactive.form.PDAcroForm
 *  org.apache.pdfbox.pdmodel.interactive.form.PDSignatureField
 *  org.slf4j.Logger
 *  org.slf4j.LoggerFactory
 */
package eu.europa.esig.dss.pdf.pdfbox.visible;

import eu.europa.esig.dss.pades.SignatureImageParameters;
import eu.europa.esig.dss.pdf.AnnotationBox;
import eu.europa.esig.dss.pdf.pdfbox.visible.PdfBoxSignatureDrawer;
import eu.europa.esig.dss.pdf.visible.DSSFontMetrics;
import eu.europa.esig.dss.pdf.visible.SignatureFieldBoxBuilder;
import eu.europa.esig.dss.pdf.visible.SignatureFieldDimensionAndPosition;
import eu.europa.esig.dss.pdf.visible.SignatureFieldDimensionAndPositionBuilder;
import eu.europa.esig.dss.utils.Utils;
import java.awt.color.ICC_Profile;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import org.apache.pdfbox.cos.COSName;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDDocumentCatalog;
import org.apache.pdfbox.pdmodel.PDPage;
import org.apache.pdfbox.pdmodel.common.PDRectangle;
import org.apache.pdfbox.pdmodel.graphics.color.PDOutputIntent;
import org.apache.pdfbox.pdmodel.interactive.annotation.PDAnnotationWidget;
import org.apache.pdfbox.pdmodel.interactive.digitalsignature.SignatureOptions;
import org.apache.pdfbox.pdmodel.interactive.form.PDAcroForm;
import org.apache.pdfbox.pdmodel.interactive.form.PDSignatureField;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public abstract class AbstractPdfBoxSignatureDrawer
implements PdfBoxSignatureDrawer,
SignatureFieldBoxBuilder {
    private static final Logger LOG = LoggerFactory.getLogger(AbstractPdfBoxSignatureDrawer.class);
    private static final String CMYK_PROFILE_NAME = "cmyk";
    private static final String RGB_PROFILE_NAME = "rgb";
    private static final String OUTPUT_INTENT_SRGB_PROFILE = "sRGB";
    protected SignatureImageParameters parameters;
    protected PDDocument document;
    protected SignatureOptions signatureOptions;

    protected AbstractPdfBoxSignatureDrawer() {
    }

    public void init(SignatureImageParameters parameters, PDDocument document, SignatureOptions signatureOptions) throws IOException {
        this.assertSignatureParametersAreValid(parameters);
        this.parameters = parameters;
        this.document = document;
        this.signatureOptions = signatureOptions;
        this.checkColorSpace(document);
    }

    private void assertSignatureParametersAreValid(SignatureImageParameters parameters) {
        if (parameters == null || parameters.getImage() == null && parameters.getTextParameters().isEmpty()) {
            throw new IllegalArgumentException("Neither image nor text parameters are defined!");
        }
    }

    public SignatureFieldDimensionAndPosition buildSignatureFieldBox() {
        PDPage originalPage = this.document.getPage(this.parameters.getFieldParameters().getPage() - 1);
        PDRectangle mediaBox = originalPage.getMediaBox();
        AnnotationBox pageBox = new AnnotationBox(mediaBox.getLowerLeftX(), mediaBox.getLowerLeftY(), mediaBox.getUpperRightX(), mediaBox.getUpperRightY());
        return new SignatureFieldDimensionAndPositionBuilder(this.parameters, this.getDSSFontMetrics(), pageBox, originalPage.getRotation()).setSignatureFieldAnnotationBox(this.getSignatureFieldAnnotationBox()).build();
    }

    protected abstract DSSFontMetrics getDSSFontMetrics();

    protected void checkColorSpace(PDDocument pdDocument) throws IOException {
        if (!this.parameters.isEmpty()) {
            PDDocumentCatalog catalog = pdDocument.getDocumentCatalog();
            List profiles = catalog.getOutputIntents();
            String colorSpaceName = this.getExpectedColorSpaceName();
            if (Utils.isCollectionEmpty((Collection)profiles)) {
                this.addColorSpace(catalog, colorSpaceName);
            } else if (profiles.size() > 1) {
                LOG.warn("PDF contains multiple color spaces. Be aware: not compatible with PDF/A.");
            } else if (COSName.DEVICECMYK.getName().equals(colorSpaceName) && !this.isProfilePresent(profiles, CMYK_PROFILE_NAME)) {
                LOG.warn("PDF does not contain a CMYK profile! Be aware: not compatible with PDF/A.");
            } else if (COSName.DEVICERGB.getName().equals(colorSpaceName) && !this.isProfilePresent(profiles, RGB_PROFILE_NAME)) {
                LOG.warn("PDF does not contain an RGB profile! Be aware: not compatible with PDF/A.");
            }
        }
    }

    protected abstract String getExpectedColorSpaceName() throws IOException;

    protected void addColorSpace(PDDocumentCatalog catalog, String colorSpaceName) throws IOException {
        if (COSName.DEVICERGB.getName().equals(colorSpaceName) || COSName.DEVICEGRAY.getName().equals(colorSpaceName)) {
            int colorSpace = 1000;
            String outputCondition = OUTPUT_INTENT_SRGB_PROFILE;
            ICC_Profile iccProfile = ICC_Profile.getInstance(colorSpace);
            try (ByteArrayInputStream is = new ByteArrayInputStream(iccProfile.getData());){
                PDOutputIntent outputIntent = new PDOutputIntent(this.document, (InputStream)is);
                outputIntent.setOutputCondition(outputCondition);
                outputIntent.setOutputConditionIdentifier(outputCondition);
                catalog.setOutputIntents(Collections.singletonList(outputIntent));
            }
            LOG.info("No color profile is present in the provided document. A new color profile '{}' has been added.", (Object)outputCondition);
        } else {
            LOG.warn("Color space '{}' is not supported. Be aware: the produced PDF may be not compatible with PDF/A.", (Object)colorSpaceName);
        }
    }

    private boolean isProfilePresent(List<PDOutputIntent> profiles, String profileName) {
        for (PDOutputIntent profile : profiles) {
            if (!(Utils.isStringNotEmpty((String)profile.getInfo()) && profile.getInfo().toLowerCase().contains(profileName) || Utils.isStringNotEmpty((String)profile.getOutputCondition()) && profile.getOutputCondition().toLowerCase().contains(profileName)) && (!Utils.isStringNotEmpty((String)profile.getOutputConditionIdentifier()) || !profile.getOutputConditionIdentifier().toLowerCase().contains(profileName))) continue;
            return true;
        }
        return false;
    }

    private AnnotationBox getSignatureFieldAnnotationBox() {
        PDAnnotationWidget pdAnnotationWidget;
        List widgets;
        PDSignatureField signatureField = this.getExistingSignatureFieldToFill();
        if (signatureField != null && Utils.isCollectionNotEmpty((Collection)(widgets = signatureField.getWidgets())) && (pdAnnotationWidget = (PDAnnotationWidget)widgets.get(0)) != null) {
            PDRectangle rectangle = pdAnnotationWidget.getRectangle();
            return new AnnotationBox(rectangle.getLowerLeftX(), rectangle.getLowerLeftY(), rectangle.getUpperRightX(), rectangle.getUpperRightY());
        }
        return null;
    }

    private PDSignatureField getExistingSignatureFieldToFill() {
        PDSignatureField signatureField;
        PDAcroForm acroForm;
        String signatureFieldId = this.parameters.getFieldParameters().getFieldId();
        if (Utils.isStringNotEmpty((String)signatureFieldId) && (acroForm = this.document.getDocumentCatalog().getAcroForm()) != null && (signatureField = (PDSignatureField)acroForm.getField(signatureFieldId)) != null) {
            return signatureField;
        }
        return null;
    }
}

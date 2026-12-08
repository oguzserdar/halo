module engine_e1f952 (
    input clk,
    input srst_n,
    input step,
    output reg [3:0] cnt,
    output done
);
  wire last = (cnt == 4'd10);
  always @(posedge clk) begin
    if (!srst_n) begin cnt <= 4'd0; end
    else begin
      if (step) cnt <= last ? 4'd0 : cnt + 1'b1;
    end
  end
  assign done = last;
endmodule

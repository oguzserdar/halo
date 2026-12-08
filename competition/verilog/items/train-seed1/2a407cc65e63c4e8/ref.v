module block_51b274 (
    input clk,
    input srst_n,
    input step,
    output reg [2:0] cnt,
    output done
);
  wire last = (cnt == 3'd0);
  always @(posedge clk) begin
    if (!srst_n) begin cnt <= 3'd6; end
    else begin
      if (step) cnt <= last ? 3'd6 : cnt - 1'b1;
    end
  end
  assign done = last;
endmodule

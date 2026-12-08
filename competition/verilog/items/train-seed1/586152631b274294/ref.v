module stage_6db972 (
    input clk,
    input srst_n,
    input step,
    output reg [2:0] cnt,
    output done
);
  reg t;
  wire last = (cnt == 3'd0);
  always @(posedge clk) begin
    if (!srst_n) begin cnt <= 3'd7; t <= 1'b0; end
    else begin
      t <= step && last;
      if (step) cnt <= last ? 3'd7 : cnt - 1'b1;
    end
  end
  assign done = t;
endmodule

module logic_a2026a (
    input clk,
    input srst,
    input step,
    output reg [2:0] cnt,
    output done
);
  reg t;
  wire last = (cnt == 3'd0);
  always @(posedge clk) begin
    if (srst) begin cnt <= 3'd6; t <= 1'b0; end
    else begin
      t <= step && last;
      if (step) cnt <= last ? 3'd6 : cnt - 1'b1;
    end
  end
  assign done = t;
endmodule

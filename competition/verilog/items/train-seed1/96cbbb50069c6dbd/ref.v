module stage_d3d8a3 (
    input clk,
    input srst,
    input step,
    output reg [3:0] cnt,
    output done
);
  reg t;
  wire last = (cnt == 4'd8);
  always @(posedge clk) begin
    if (srst) begin cnt <= 4'd0; t <= 1'b0; end
    else begin
      t <= step && last;
      if (step) cnt <= last ? 4'd0 : cnt + 1'b1;
    end
  end
  assign done = t;
endmodule
